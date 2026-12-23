#include "ge/app/fields.hpp"
#include "ge/app/input.hpp"
#include "ge/app/scene.hpp"
#include "ge/app/time.hpp"
#include "ge/mod/clock/clock.gen.hpp"
#include "ge/mod/grid2d/cells.hpp"
#include "ge/mod/grid2d/grid2d.gen.hpp"
#include "ge/mod/jobs/jobs.gen.hpp"
#include "ge/mod/nav2d/nav2d.gen.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/reserve/stock.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <map>
#include <optional>
#include <vector>

namespace ge::mod::jobs {

namespace {

constexpr std::uint32_t none = 4294967295U;
constexpr std::uint32_t free_state = 0U;
constexpr std::uint32_t going = 1U;
constexpr std::uint32_t at_work = 2U;
constexpr std::uint32_t fetching = 3U;
constexpr std::uint32_t delivering = 4U;
constexpr std::uint32_t off_duty = 5U;
constexpr std::uint32_t walker_arrived = 2U;
constexpr std::uint32_t walker_no_way = 3U;
constexpr std::uint32_t retry_ticks = 30U;

/// The hour of the day and how many hours a tick lasts, from the oldest clock.
struct Hours {
    float hour = 12.0F;
    float per_tick = 1.0F / 216000.0F; // a tick of 1/60 s in hours, without a clock
    float tick = 1.0F / 60.0F;
};

Hours hours_of(ecs::World& world) {
    Hours hours;
    if (const auto* time = world.resource<app::Time>(); time != nullptr) {
        hours.tick = time->fixed_delta;
        hours.per_tick = hours.tick / 3600.0F;
    }
    bool found = false;
    world.each<const clock::Clock>([&](ecs::Entity, const clock::Clock& clock) {
        if (!found) {
            found = true;
            hours.hour = clock.hour;
            hours.per_tick = hours.tick / (std::max(clock.day_seconds, 0.001F) / 24.0F);
        }
    });
    return hours;
}

bool on_duty(const Worker& worker, float hour) {
    if (worker.start_hour == worker.end_hour) {
        return true;
    }
    if (worker.start_hour < worker.end_hour) {
        return hour >= worker.start_hour && hour < worker.end_hour;
    }
    return hour >= worker.start_hour || hour < worker.end_hour;
}

bool down(const ecs::World& world, std::uint32_t action) {
    const auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    return actions != nullptr && names != nullptr && action < names->names.size() &&
           actions->down(names->names[action]);
}

bool pressed(const ecs::World& world, std::uint32_t action) {
    const auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    return actions != nullptr && names != nullptr && action < names->names.size() &&
           actions->pressed(names->names[action]);
}

void press(ecs::World& world, std::uint32_t action) {
    auto* actions = world.resource<app::Actions>();
    const auto* names = world.resource<app::ActionNames>();
    if (actions != nullptr && names != nullptr && action < names->names.size()) {
        actions->raise(names->names[action]);
    }
}

struct Point {
    float x = 0.0F;
    float y = 0.0F;
};

float distance(Point a, Point b) {
    return std::hypot(a.x - b.x, a.y - b.y);
}

/// Where an entity is: its Position, or that of the entity it belongs to.
std::optional<Point> place_of(const ecs::World& world, ecs::Entity entity) {
    if (const auto* at = world.get<transform2d::Position>(entity); at != nullptr) {
        return Point{at->x, at->y};
    }
    if (const auto* owner = world.get<transform2d::Owner>(entity); owner != nullptr) {
        const ecs::Entity up = ecs::Entity::from_link(owner->entity);
        if (world.is_alive(up)) {
            if (const auto* at = world.get<transform2d::Position>(up); at != nullptr) {
                return Point{at->x, at->y};
            }
        }
    }
    return std::nullopt;
}

/// Sends a walker to the cell a point is in.
void send(ecs::World& world, ecs::Entity entity, Point to) {
    auto* walker = world.get<nav2d::Walker>(entity);
    if (walker == nullptr) {
        return;
    }
    const std::optional<grid2d::Layout> layout = grid2d::layout_of(world, walker->grid);
    if (!layout) {
        return;
    }
    walker->goal_col = std::clamp(layout->col_at(to.x), 0, layout->columns - 1);
    walker->goal_row = std::clamp(layout->row_at(to.y), 0, layout->rows - 1);
    walker->go = true;
}

/// A workplace as the systems see it during one tick.
struct Site {
    ecs::Entity entity;
    Workplace* place = nullptr;
    Point at;
    float lead = 0.0F;
    float watched = 0.0F;
};

/// Whether a workplace can pay its workers for this tick (one that pays nothing always can).
bool payable(ecs::World& world, const Site& site, const Hours& hours) {
    const Workplace& place = *site.place;
    return place.wage <= 0.0F ||
           reserve::can_spend(world, place.wage_kind, place.wage * hours.per_tick, site.entity);
}

/// Whether the number the workplace watches says to stop for now (see Workplace.halt).
bool halted(const ecs::World& world, ecs::Entity entity, const Workplace& place) {
    const auto* table = world.resource<app::FieldTable>();
    if (table == nullptr || place.halt >= table->entries.size()) {
        return false;
    }
    const app::FieldEntry& entry = table->entries[place.halt];
    if (entry.component == nullptr || entry.component->read == nullptr) {
        return false;
    }
    const auto value = entry.component->read(world, entity, entry.field);
    return value && app::scalar_as<float>(*value) >= place.halt_at;
}

/// Whether workers may come: shown how, switched on and not halted.
bool may_come(const ecs::World& world, ecs::Entity entity, const Workplace& place) {
    return place.taught >= place.teach && !world.has<transform2d::Disabled>(entity) &&
           !halted(world, entity, place);
}

std::vector<Site> sites_of(ecs::World& world) {
    std::vector<Site> sites;
    world.each<Workplace, transform2d::Position>(
        [&](ecs::Entity entity, Workplace& place, const transform2d::Position& at) {
            place.open = may_come(world, entity, place);
            sites.push_back({entity, &place, {at.x, at.y}});
        });
    return sites;
}

Site* site_by_link(std::vector<Site>& sites, std::uint64_t link) {
    for (Site& site : sites) {
        if (site.entity.to_link() == link) {
            return &site;
        }
    }
    return nullptr;
}

bool accepts(const Workplace& place, const Worker& worker) {
    return place.trade == none || place.trade == worker.trade ||
           (place.hires && worker.trade == none);
}

/// A stock that hauling reaches: a Supply or a Demand.
struct Stock {
    ecs::Entity entity;
    Point at;
    std::uint32_t kind = 0;
    float amount = 0.0F;
    float room = 0.0F; // what it offers (a supply) or wants (a demand)
    std::int32_t priority = 0;
};

struct Stocks {
    std::vector<Stock> supplies;
    std::vector<Stock> demands;
};

/// Counts what one worker takes and promises, freeing it when its place is gone or closed or
/// when its hours are over.
void count_worker(ecs::World& world, std::vector<Site>& sites, float hour, ecs::Entity entity,
                  Worker& worker) {
    const bool works = worker.state == going || worker.state == at_work;
    if (worker.state == off_duty && on_duty(worker, hour)) {
        worker.state = free_state;
    }
    if ((worker.state == free_state || works) && !on_duty(worker, hour)) {
        worker.state = off_duty;
        worker.place = 0U;
        return;
    }
    if (works) {
        Site* site = site_by_link(sites, worker.place);
        if (site == nullptr || !site->place->open || world.has<transform2d::Disabled>(entity)) {
            worker.state = free_state;
            worker.place = 0U;
            return;
        }
        site->place->taken += 1U;
    }
    if (worker.state == fetching) {
        if (auto* supply = world.get<Supply>(ecs::Entity::from_link(worker.place));
            supply != nullptr) {
            supply->promised += worker.load;
        }
    }
    if (worker.state == fetching || worker.state == delivering) {
        if (auto* demand = world.get<Demand>(ecs::Entity::from_link(worker.target));
            demand != nullptr) {
            demand->coming += worker.state == fetching ? worker.load : worker.carry;
        }
    }
}

/// Counts what every Workplace, Supply and Demand has from what the workers do now, and frees
/// the workers whose place is gone, closed or (for the ones that work) out of their hours.
void count(ecs::World& world, std::vector<Site>& sites, float hour) {
    for (const Site& site : sites) {
        site.place->taken = 0U;
    }
    world.each<Supply>([](ecs::Entity, Supply& supply) { supply.promised = 0.0F; });
    world.each<Demand>([](ecs::Entity, Demand& demand) { demand.coming = 0.0F; });
    world.each<Worker>([&](ecs::Entity entity, Worker& worker) {
        count_worker(world, sites, hour, entity, worker);
    });
}

Stocks stocks_of(ecs::World& world) {
    Stocks stocks;
    world.each<const Supply, const reserve::Reserve>([&](ecs::Entity entity, const Supply& supply,
                                                         const reserve::Reserve& stock) {
        const std::optional<Point> at = place_of(world, entity);
        const float offered = stock.amount - std::max(supply.keep, stock.floor) - supply.promised;
        if (at && offered > 0.0F) {
            stocks.supplies.push_back({entity, *at, stock.kind, stock.amount, offered, 0});
        }
    });
    world.each<const Demand, const reserve::Reserve>(
        [&](ecs::Entity entity, const Demand& demand, const reserve::Reserve& stock) {
            const std::optional<Point> at = place_of(world, entity);
            const float want = demand.want > 0.0F ? std::min(demand.want, stock.max) : stock.max;
            const float wanted = want - stock.amount - demand.coming;
            if (at && wanted > 0.0F) {
                stocks.demands.push_back(
                    {entity, *at, stock.kind, stock.amount, wanted, demand.priority});
            }
        });
    return stocks;
}

/// The best workplace for a worker: open, with a free slot, wanting its trade; the highest
/// priority, then the nearest.
Site* best_site(std::vector<Site>& sites, const Worker& worker, Point from) {
    Site* best = nullptr;
    float best_distance = 0.0F;
    for (Site& site : sites) {
        const Workplace& place = *site.place;
        if (!place.open || place.unpaid || place.taken >= place.slots || !accepts(place, worker)) {
            continue;
        }
        const float far = distance(from, site.at);
        const bool better = best == nullptr || place.priority > best->place->priority ||
                            (place.priority == best->place->priority && far < best_distance);
        if (better) {
            best = &site;
            best_distance = far;
        }
    }
    return best;
}

void take_site(ecs::World& world, ecs::Entity entity, Worker& worker, Site& site) {
    if (worker.trade == none) {
        worker.trade = site.place->trade;
    }
    worker.state = going;
    worker.place = site.entity.to_link();
    site.place->taken += 1U;
    send(world, entity, site.at);
}

/// Gives a worker who hauls a load: the demand of highest priority, then the nearest supply
/// of its kind. False when there is nothing to carry.
bool take_load(ecs::World& world, ecs::Entity entity, Worker& worker, Point from, Stocks& stocks) {
    Stock* best_demand = nullptr;
    Stock* best_supply = nullptr;
    float best_distance = 0.0F;
    for (Stock& demand : stocks.demands) {
        for (Stock& supply : stocks.supplies) {
            if (supply.kind != demand.kind || supply.room <= 0.0F || demand.room <= 0.0F ||
                supply.entity == demand.entity) {
                continue;
            }
            const float far = distance(from, supply.at) + distance(supply.at, demand.at);
            const bool better = best_demand == nullptr || demand.priority > best_demand->priority ||
                                (demand.priority == best_demand->priority && far < best_distance);
            if (better) {
                best_demand = &demand;
                best_supply = &supply;
                best_distance = far;
            }
        }
    }
    if (best_demand == nullptr) {
        return false;
    }
    const float load = std::min({worker.capacity, best_demand->room, best_supply->room});
    best_demand->room -= load;
    best_supply->room -= load;
    worker.state = fetching;
    worker.place = best_supply->entity.to_link();
    worker.target = best_demand->entity.to_link();
    worker.carry_kind = best_demand->kind;
    worker.carry = 0.0F;
    worker.load = load;
    send(world, entity, best_supply->at);
    return true;
}

/// The free worker nearest to a point within reach, and how many there are.
struct Pupils {
    ecs::Entity nearest;
    std::uint32_t count = 0;
};

Pupils pupils_near(ecs::World& world, Point from, float reach) {
    Pupils found;
    float nearest = 0.0F;
    world.each<const Worker, const transform2d::Position>(
        [&](ecs::Entity entity, const Worker& worker, const transform2d::Position& at) {
            const float far = distance(from, {at.x, at.y});
            if (worker.state != free_state || far > reach ||
                world.has<transform2d::Disabled>(entity)) {
                return;
            }
            found.count += 1U;
            if (found.nearest.is_null() || far < nearest) {
                found.nearest = entity;
                nearest = far;
            }
        });
    return found;
}

void teach(ecs::World& world, std::vector<Site>& sites) {
    world.each<Teacher, const transform2d::Position>(
        [&](ecs::Entity, Teacher& teacher, const transform2d::Position& position) {
            const Point from{position.x, position.y};
            const Pupils pupils = pupils_near(world, from, teacher.reach);
            teacher.free = pupils.count;
            if (!pressed(world, teacher.action)) {
                return;
            }
            Site* site = nullptr;
            for (Site& candidate : sites) {
                const Workplace& place = *candidate.place;
                const float far = distance(from, candidate.at);
                if (place.open && !place.unpaid && place.taken < place.slots &&
                    far <= teacher.reach && (site == nullptr || far < distance(from, site->at))) {
                    site = &candidate;
                }
            }
            const ecs::Entity pupil = pupils.nearest;
            if (site == nullptr || pupil.is_null()) {
                press(world, teacher.refused);
                return;
            }
            Worker& worker = *world.get<Worker>(pupil);
            worker.trade = site->place->trade;
            take_site(world, pupil, worker, *site);
            teacher.shown += 1U;
            press(world, teacher.done);
        });
}

} // namespace

void assign(ecs::World& world) {
    const Hours hours = hours_of(world);
    std::vector<Site> sites = sites_of(world);
    for (const Site& site : sites) {
        site.place->unpaid = !payable(world, site, hours);
    }
    count(world, sites, hours.hour);
    teach(world, sites);
    Stocks stocks = stocks_of(world);
    std::vector<ecs::Entity> free_workers;
    world.each<Worker>([&](ecs::Entity entity, Worker& worker) {
        if (worker.state != free_state || world.has<transform2d::Disabled>(entity)) {
            return;
        }
        if (worker.wait > 0U) {
            worker.wait -= 1U;
            return;
        }
        free_workers.push_back(entity);
    });
    for (const ecs::Entity entity : free_workers) {
        Worker& worker = *world.get<Worker>(entity);
        const std::optional<Point> from = place_of(world, entity);
        if (!from) {
            continue;
        }
        if (Site* site = worker.hauls ? nullptr : best_site(sites, worker, *from);
            site != nullptr) {
            take_site(world, entity, worker, *site);
        } else if (!worker.hauls || !take_load(world, entity, worker, *from, stocks)) {
            worker.wait = retry_ticks;
        }
    }
}

namespace {

/// The bonuses of the leads at work and of the overseers near, for every site.
void bonuses(ecs::World& world, std::vector<Site>& sites) {
    world.each<const Worker, const Lead>([&](ecs::Entity, const Worker& worker, const Lead& lead) {
        if (worker.state == at_work) {
            if (Site* site = site_by_link(sites, worker.place); site != nullptr) {
                site->lead += lead.bonus;
            }
        }
    });
    world.each<const Overseer, const transform2d::Position>(
        [&](ecs::Entity entity, const Overseer& overseer, const transform2d::Position& at) {
            if (world.has<transform2d::Disabled>(entity)) {
                return;
            }
            for (Site& site : sites) {
                if (distance({at.x, at.y}, site.at) <= overseer.reach) {
                    site.watched = std::max(site.watched, overseer.bonus);
                }
            }
        });
}

/// One tick of a worker who works (or is on its way to work).
void labour(ecs::World& world, ecs::Entity entity, Worker& worker, std::vector<Site>& sites,
            const Hours& hours) {
    Site* site = site_by_link(sites, worker.place);
    const std::optional<Point> at = place_of(world, entity);
    if (site == nullptr || !at) {
        return;
    }
    Workplace& place = *site->place;
    if (worker.state == going) {
        const auto* walker = world.get<nav2d::Walker>(entity);
        const bool arrived =
            walker == nullptr || walker->state == walker_arrived || walker->state == walker_no_way;
        if (distance(*at, site->at) > place.reach && !arrived) {
            return;
        }
        worker.state = at_work;
    }
    if (place.wage > 0.0F &&
        !reserve::spend(world, place.wage_kind, place.wage * hours.per_tick, site->entity)) {
        place.unpaid = true;
        worker.state = free_state;
        worker.place = 0U;
        return;
    }
    place.effort += worker.skill * (1.0F + site->lead);
    place.working += 1U;
    worker.hours += hours.per_tick;
    worker.skill = std::min(worker.skill + worker.learn * hours.per_tick,
                            std::max(worker.skill_max, worker.skill));
}

bool arrived(const ecs::World& world, ecs::Entity entity) {
    const auto* walker = world.get<nav2d::Walker>(entity);
    return walker == nullptr || walker->state == walker_arrived || walker->state == walker_no_way;
}

/// One tick of a worker who carries goods.
void haul(ecs::World& world, ecs::Entity entity, Worker& worker) {
    const ecs::Entity supply = ecs::Entity::from_link(worker.place);
    const ecs::Entity demand = ecs::Entity::from_link(worker.target);
    const bool supply_there = world.is_alive(supply) && world.has<Supply>(supply);
    const bool demand_there = world.is_alive(demand) && world.has<Demand>(demand);
    if (!demand_there || (worker.state == fetching && !supply_there)) {
        worker.state = free_state;
        worker.carry = 0.0F;
        return;
    }
    if (!arrived(world, entity)) {
        return;
    }
    if (worker.state == fetching) {
        const reserve::Reserve* stock = world.get<reserve::Reserve>(supply);
        const float keep = std::max(world.get<Supply>(supply)->keep, 0.0F);
        const float offered = stock != nullptr ? std::max(stock->amount - keep, 0.0F) : 0.0F;
        worker.carry =
            reserve::drain(world, worker.carry_kind, std::min(worker.load, offered), supply);
        worker.load = 0.0F;
        if (worker.carry <= 0.0F) {
            worker.state = free_state;
            return;
        }
        worker.state = delivering;
        if (const std::optional<Point> to = place_of(world, demand); to) {
            send(world, entity, *to);
        }
        return;
    }
    static_cast<void>(reserve::give(world, worker.carry_kind, worker.carry, demand));
    worker.carry = 0.0F;
    worker.state = free_state;
}

void hands(ecs::World& world, std::vector<Site>& sites, const Hours& hours) {
    world.each<Hand, const transform2d::Position>(
        [&](ecs::Entity entity, Hand& hand, const transform2d::Position& at) {
            hand.working = false;
            hand.place = 0U;
            if (!down(world, hand.action) || world.has<transform2d::Disabled>(entity)) {
                return;
            }
            Site* nearest = nullptr;
            for (Site& site : sites) {
                const float far = distance({at.x, at.y}, site.at);
                const bool closer = nearest == nullptr || far < distance({at.x, at.y}, nearest->at);
                if (far <= hand.reach && closer && !world.has<transform2d::Disabled>(site.entity)) {
                    nearest = &site;
                }
            }
            if (nearest == nullptr) {
                return;
            }
            nearest->place->effort += hand.power * (1.0F + nearest->watched);
            nearest->place->taught += hand.power * hours.tick;
            hand.working = true;
            hand.place = nearest->entity.to_link();
        });
}

} // namespace

void work(ecs::World& world) {
    const Hours hours = hours_of(world);
    std::vector<Site> sites = sites_of(world);
    for (const Site& site : sites) {
        site.place->effort = 0.0F;
        site.place->working = 0U;
    }
    bonuses(world, sites);
    world.each<Worker>([&](ecs::Entity entity, Worker& worker) {
        if (world.has<transform2d::Disabled>(entity)) {
            return;
        }
        if (worker.state == going || worker.state == at_work) {
            labour(world, entity, worker, sites, hours);
        } else if (worker.state == fetching || worker.state == delivering) {
            haul(world, entity, worker);
        }
    });
    for (const Site& site : sites) {
        site.place->effort *= 1.0F + site.watched;
    }
    hands(world, sites, hours);
    for (const Site& site : sites) {
        site.place->open = may_come(world, site.entity, *site.place);
    }
}

} // namespace ge::mod::jobs
