#include "ge/mod/ownership/ownership.gen.hpp"
#include "ge/mod/reserve/reserve.gen.hpp"
#include "ge/mod/reserve/stock.hpp"
#include "ge/mod/tag/tag.gen.hpp"
#include "ge/mod/transform2d/transform2d.gen.hpp"

#include <cstdint>
#include <map>
#include <utility>
#include <vector>

namespace ge::mod::ownership {

namespace {

constexpr std::uint32_t none = 4294967295U;

/// What each owner has: in goods, in stocks, and by category.
struct Holdings {
    std::map<std::uint32_t, double> goods;
    std::map<std::uint32_t, double> stocks;
    std::map<std::pair<std::uint32_t, std::uint32_t>, double> by_category;
};

Holdings holdings_of(ecs::World& world) {
    std::map<std::uint32_t, float> prices;
    world.each<const Price>([&prices](ecs::Entity, const Price& price) {
        prices.try_emplace(price.kind, price.value);
    });
    Holdings holdings;
    world.each<Asset>([&holdings, &world](ecs::Entity entity, Asset& asset) {
        asset.value = world.has<transform2d::Disabled>(entity) ? 0.0F : asset.base * asset.factor;
        holdings.goods[asset.owner] += static_cast<double>(asset.value);
        holdings.by_category[{asset.owner, asset.category}] += static_cast<double>(asset.value);
    });
    world.each<Stockpile, const reserve::Reserve>(
        [&](ecs::Entity, Stockpile& pile, const reserve::Reserve& stock) {
            const auto price = prices.find(stock.kind);
            pile.value = price != prices.end() ? stock.amount * price->second : 0.0F;
            holdings.stocks[pile.owner] += static_cast<double>(pile.value);
            holdings.by_category[{pile.owner, pile.category}] += static_cast<double>(pile.value);
        });
    return holdings;
}

double held(const std::map<std::uint32_t, double>& totals, std::uint32_t owner) {
    const auto found = totals.find(owner);
    return found != totals.end() ? found->second : 0.0;
}

} // namespace

void appraise(ecs::World& world) {
    const Holdings holdings = holdings_of(world);
    std::vector<ecs::Entity> estates;
    world.each<Estate>([&estates](ecs::Entity entity, Estate&) { estates.push_back(entity); });
    for (const ecs::Entity entity : estates) {
        const auto* tag = world.get<tag::Tag>(entity);
        const reserve::Reserve* cash = nullptr;
        if (const std::uint32_t kind = world.get<Estate>(entity)->cash_kind; kind != none) {
            cash = reserve::stock_of(world, kind, entity);
        }
        Estate& estate = *world.get<Estate>(entity);
        estate.cash = cash != nullptr ? static_cast<double>(cash->amount) : 0.0;
        estate.goods = tag != nullptr ? held(holdings.goods, tag->tag) : 0.0;
        estate.stocks = tag != nullptr ? held(holdings.stocks, tag->tag) : 0.0;
        estate.total = estate.cash + estate.goods + estate.stocks + estate.extra;
    }
    for (const ecs::Entity entity : estates) {
        Estate& estate = *world.get<Estate>(entity);
        std::uint32_t place = 1;
        for (const ecs::Entity other : estates) {
            place += world.get<Estate>(other)->total > estate.total ? 1U : 0U;
        }
        estate.place = place;
    }
    world.each<Tally>([&holdings](ecs::Entity, Tally& tally) {
        const auto found = holdings.by_category.find({tally.owner, tally.category});
        tally.total = found != holdings.by_category.end() ? found->second : 0.0;
        const double all = held(holdings.goods, tally.owner) + held(holdings.stocks, tally.owner);
        tally.share = all > 0.0 ? static_cast<float>(tally.total / all) : 0.0F;
    });
}

} // namespace ge::mod::ownership
