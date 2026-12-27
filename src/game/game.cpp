#include "ge/game/game.hpp"

#include "ge/app/text.hpp"
#include "ge/core/path.hpp"
#include "ge/game/gltf.hpp"

#include "check.hpp"
#include "scenario_read.hpp"

#include <algorithm>
#include <fstream>
#include <iterator>
#include <set>
#include <string>
#include <utility>

namespace ge::game {

FileReader disk_reader() {
    return [](const std::string& path) -> std::optional<std::string> {
        std::ifstream stream(core::path_from_utf8(path), std::ios::binary);
        if (!stream) {
            return std::nullopt;
        }
        return std::string(std::istreambuf_iterator<char>(stream),
                           std::istreambuf_iterator<char>());
    };
}

namespace {

using namespace detail;

/// Most names a set field can hold: one bit of its u32 per name.
constexpr std::size_t max_set_size = 32;

/// Where a built-in list comes from, as a sentence ending.
std::string built_in_source(const std::string& list) {
    if (list == "atlas") {
        return "the manifest's \"atlases\" files";
    }
    if (list == "model") {
        return "the manifest's \"models\" files";
    }
    if (list == "model_animation") {
        return "the animations of the manifest's \"models\" files";
    }
    if (list == "model_socket") {
        return "the socket_<name> nodes of the manifest's \"models\" files";
    }
    if (list == "grid") {
        return "the manifest's \"grids\" files";
    }
    if (list == "prefab") {
        return "the manifest's \"prefabs\" files";
    }
    return list == "string" ? "the manifest's \"strings\" files"
                            : "the fields of the game's modules";
}

/// The manifest key that fills the built-in list `ref`, or "lists" for a list of the game's own.
std::string manifest_key_of(const std::string& ref) {
    if (ref == "atlas") {
        return "atlases";
    }
    if (ref == "model" || ref == "model_animation" || ref == "model_socket") {
        return "models";
    }
    if (ref == "grid") {
        return "grids";
    }
    if (ref == "field") {
        return "modules";
    }
    if (ref == "prefab") {
        return "prefabs";
    }
    return ref == "string" ? "strings" : "lists";
}

/// One name given for a ref field: it must be in the game's list, and in a set
/// it must be among the first 32 names, which are the ones a bit mask can hold.
void check_ref_name(Checker& checker, const std::string& path, const FieldDef& field,
                    const std::vector<std::string>& names, const std::string& name) {
    if (names.empty()) {
        checker.error(path, "this field names an item of the game's " + field.ref +
                                " list, but the game declares none (see the manifest's " +
                                manifest_key_of(field.ref) + ")");
        return;
    }
    const auto found = std::find(names.begin(), names.end(), name);
    if (found == names.end()) {
        checker.error(path, "no " + field.ref + " is named \"" + name + "\"" +
                                suggestion(name, names) + " (expected one of: " + join(names) +
                                ")");
    } else if (field.ref_set && static_cast<std::size_t>(found - names.begin()) >= max_set_size) {
        checker.error(path, "\"" + name + "\" is past the first " + std::to_string(max_set_size) +
                                " " + field.ref + " names: a set holds no more");
    }
}

/// A u32 field that refers to a list of the game (an atlas, say) may name the
/// item instead of giving its index; a number must be a valid index. A set
/// field takes an array of names, or a single name, or a bit mask.
void check_ref_value(const Context& context, Checker& checker, const std::string& path,
                     const FieldDef& field, const json::Value& value) {
    const auto table = context.refs.find(field.ref);
    const std::vector<std::string> none;
    const std::vector<std::string>& names = table == context.refs.end() ? none : table->second;
    if (value.is_string()) {
        check_ref_name(checker, path, field, names, value.as_string());
        return;
    }
    if (field.ref_set && value.is_array()) {
        for (std::size_t i = 0; i < value.items().size(); ++i) {
            const json::Value& item = value.items()[i];
            if (item.is_string()) {
                check_ref_name(checker, index_path(path, i), field, names, item.as_string());
            } else {
                checker.error(index_path(path, i),
                              "expected a " + field.ref + " name, found " + describe(item));
            }
        }
        return;
    }
    check_value(checker, path, field.type, value);
    if (!field.ref_set && value.is_int() && !names.empty() &&
        value.as_int() >= static_cast<std::int64_t>(names.size())) {
        checker.error(path, "there is no " + field.ref + " number " +
                                std::to_string(value.as_int()) + " (the game has " +
                                std::to_string(names.size()) + ": " + join(names) + ")");
    }
}

void read_component_fields(const Context& context, Checker& checker, const json::Value& value,
                           const std::string& path, const ComponentDef& component,
                           ComponentData& out) {
    const json::Value* fields = checker.object(value, path);
    if (fields == nullptr) {
        return;
    }
    const std::vector<std::string> names = names_of(component.fields);
    for (const auto& member : fields->members()) {
        const FieldDef* field = component.find_field(member.first);
        const std::string field_path = join_path(path, member.first);
        if (field == nullptr) {
            checker.error(field_path,
                          "unknown field" + suggestion(member.first, names) +
                              (names.empty() ? " (this component has no fields)"
                                             : " (expected one of: " + join(names) + ")"));
            continue;
        }
        if (field->ref.empty()) {
            check_value(checker, field_path, field->type, member.second);
        } else {
            check_ref_value(context, checker, field_path, *field, member.second);
        }
    }
    out.fields = *fields;
}

/// Reads the `components` object of a prefab or an entity.
std::vector<ComponentData> read_components(const Context& context, Checker& checker,
                                           const json::Value& value, const std::string& path) {
    std::vector<ComponentData> result;
    const json::Value* object = checker.object(value, path);
    if (object == nullptr) {
        return result;
    }
    std::vector<std::string> known;
    for (const std::string& module_name : context.modules) {
        const ModuleDef* module = context.catalog->find_module(module_name);
        if (module == nullptr) {
            continue;
        }
        for (const ComponentDef& component : module->components) {
            known.push_back(module_name + "." + component.name);
        }
    }
    for (const auto& member : object->members()) {
        const std::string& key = member.first;
        const std::string component_path = join_path(path, key);
        const std::size_t dot = key.find('.');
        if (dot == std::string::npos) {
            checker.error(component_path,
                          "a component is written \"module.Component\"" + suggestion(key, known));
            continue;
        }
        const std::string module_name = key.substr(0, dot);
        if (std::find(context.modules.begin(), context.modules.end(), module_name) ==
            context.modules.end()) {
            checker.error(component_path,
                          "module \"" + module_name + "\" is not listed in the manifest's modules");
            continue;
        }
        const ComponentDef* component = context.catalog->find_component(key);
        if (component == nullptr) {
            checker.error(component_path, "unknown component" + suggestion(key, known) +
                                              " (known: " + join(known) + ")");
            continue;
        }
        ComponentData data;
        data.name = key;
        read_component_fields(context, checker, member.second, component_path, *component, data);
        result.push_back(std::move(data));
    }
    return result;
}

// ---- manifest --------------------------------------------------------------

void read_simulation(Checker& checker, const json::Value& root, Manifest& manifest) {
    const json::Value* simulation = root.find("simulation");
    if (simulation == nullptr) {
        return;
    }
    const json::Value* object = checker.object(*simulation, "simulation");
    if (object == nullptr) {
        return;
    }
    checker.reject_unknown(*object, "simulation", {"tick_rate", "seed"});
    if (const json::Value* rate = object->find("tick_rate"); rate != nullptr) {
        if (rate->is_int() && rate->as_int() >= 1 && rate->as_int() <= 1000) {
            manifest.tick_rate = static_cast<std::uint32_t>(rate->as_int());
        } else {
            checker.error("simulation.tick_rate", "expected a whole number from 1 to 1000");
        }
    }
    if (const json::Value* seed = object->find("seed"); seed != nullptr) {
        if (seed->is_int() && seed->as_int() >= 0) {
            manifest.seed = static_cast<std::uint64_t>(seed->as_int());
        } else {
            checker.error("simulation.seed", "expected a whole number, zero or more");
        }
    }
}

void read_window_size(Checker& checker, const json::Value& object, const char* key,
                      std::uint32_t& out) {
    const json::Value* size = object.find(key);
    if (size == nullptr) {
        return;
    }
    if (size->is_int() && size->as_int() >= 1 && size->as_int() <= 16384) {
        out = static_cast<std::uint32_t>(size->as_int());
    } else {
        checker.error(join_path("window", key), "expected a whole number of pixels, 1 to 16384");
    }
}

/// `window.adapt`: true (the usual range of phones, or of wide screens for a game that is wider
/// than tall) or {"min_aspect": 0.4, "max_aspect": 0.8}, the aspects (width / height) between
/// which the drawing area follows the screen.
void read_window_adapt(Checker& checker, const json::Value& object, Manifest& manifest) {
    const json::Value* adapt = object.find("adapt");
    if (adapt == nullptr) {
        return;
    }
    const bool portrait = manifest.window_width <= manifest.window_height;
    const float design =
        static_cast<float>(manifest.window_width) / static_cast<float>(manifest.window_height);
    float low = portrait ? 0.4F : 1.25F;
    float high = portrait ? 0.8F : 2.4F;
    if (adapt->is_bool()) {
        manifest.window_adapt = adapt->as_bool();
        if (!manifest.window_adapt) {
            return;
        }
    } else if (adapt->is_object()) {
        checker.reject_unknown(*adapt, "window.adapt", {"min_aspect", "max_aspect"});
        for (const auto& [key, out] : {std::pair<const char*, float*>{"min_aspect", &low},
                                       std::pair<const char*, float*>{"max_aspect", &high}}) {
            const json::Value* value = adapt->find(key);
            if (value == nullptr) {
                continue;
            }
            if (value->is_number() && value->as_real() > 0.0 && value->as_real() <= 100.0) {
                *out = static_cast<float>(value->as_real());
            } else {
                checker.error(join_path("window.adapt", key),
                              "expected a number above 0 (the width divided by the height)");
            }
        }
        manifest.window_adapt = true;
    } else {
        checker.error("window.adapt", R"(expected true, false or {"min_aspect", "max_aspect"})");
        return;
    }
    if (low > high || design < low || design > high) {
        checker.error("window.adapt",
                      "the aspects must be in order and include the window's own (" +
                          std::to_string(design) + "): min_aspect <= " + std::to_string(design) +
                          " <= max_aspect");
    }
    manifest.window_min_aspect = low;
    manifest.window_max_aspect = high;
}

void read_window(Checker& checker, const json::Value& root, Manifest& manifest) {
    const json::Value* window = root.find("window");
    if (window == nullptr) {
        return;
    }
    const json::Value* object = checker.object(*window, "window");
    if (object == nullptr) {
        return;
    }
    checker.reject_unknown(*object, "window", {"width", "height", "adapt"});
    read_window_size(checker, *object, "width", manifest.window_width);
    read_window_size(checker, *object, "height", manifest.window_height);
    read_window_adapt(checker, *object, manifest);
}

/// `settings`: the defaults of the player's options, {"display_mode": 2, "volume_music": 80}.
/// A value is a whole number, true or false (1 or 0), or a text; a name is lower_snake_case.
void read_settings(Checker& checker, const json::Value& root, Manifest& manifest) {
    const json::Value* settings = root.find("settings");
    if (settings == nullptr) {
        return;
    }
    const json::Value* object = checker.object(*settings, "settings");
    if (object == nullptr) {
        return;
    }
    for (const auto& [key, value] : object->members()) {
        const std::string path = join_path("settings", key);
        if (!is_snake(key)) {
            checker.error(path, "\"" + key +
                                    "\" must be lower_snake_case (lowercase letters, digits, "
                                    "underscores)");
            continue;
        }
        if (value.is_int()) {
            manifest.settings.emplace_back(key, std::to_string(value.as_int()));
        } else if (value.is_bool()) {
            manifest.settings.emplace_back(key, value.as_bool() ? "1" : "0");
        } else if (value.is_string()) {
            manifest.settings.emplace_back(key, value.as_string());
        } else {
            checker.error(path, "expected a whole number, true, false or a string, found " +
                                    describe(value));
        }
    }
}

void read_modules(const Context& context, Checker& checker, const json::Value& root,
                  Manifest& manifest) {
    manifest.modules = checker.texts(root, "modules", "");
    if (root.find("modules") == nullptr) {
        checker.error("", "missing required key \"modules\"");
    }
    std::vector<std::string> available;
    for (const ModuleDef& module : context.catalog->modules()) {
        available.push_back(module.name);
    }
    std::set<std::string> seen;
    for (std::size_t i = 0; i < manifest.modules.size(); ++i) {
        const std::string& name = manifest.modules[i];
        const std::string path = index_path("modules", i);
        if (!seen.insert(name).second) {
            checker.error(path, "\"" + name + "\" is listed twice");
        }
        const ModuleDef* module = context.catalog->find_module(name);
        if (module == nullptr) {
            checker.error(path, "unknown module \"" + name + "\"" + suggestion(name, available) +
                                    " (available: " + join(available) + ")");
            continue;
        }
        for (const std::string& dependency : module->depends) {
            if (std::find(manifest.modules.begin(), manifest.modules.end(), dependency) ==
                manifest.modules.end()) {
                std::string message = "module \"";
                message += name;
                message += "\" needs \"";
                message += dependency;
                message += "\", which is not listed in modules";
                checker.error(path, message);
            }
        }
    }
}

/// The settings of one module in `params`, checked against the module's declarations.
void read_module_params(Checker& checker, const ModuleDef& module, const json::Value& settings,
                        const std::string& module_path, Manifest& manifest) {
    const std::vector<std::string> names = names_of(module.params);
    for (const auto& setting : settings.members()) {
        const std::string path = join_path(module_path, setting.first);
        const ParamDef* param = module.find_param(setting.first);
        if (param == nullptr) {
            checker.error(path, "module \"" + module.name + "\" has no param named \"" +
                                    setting.first + "\"" + suggestion(setting.first, names) +
                                    (names.empty() ? " (it has no params)"
                                                   : " (expected one of: " + join(names) + ")"));
            continue;
        }
        if (!module::value_fits(param->type, setting.second)) {
            check_value(checker, path, param->type, setting.second);
            continue;
        }
        const bool below = param->min.is_number() && setting.second.is_number() &&
                           setting.second.as_real() < param->min.as_real();
        const bool above = param->max.is_number() && setting.second.is_number() &&
                           setting.second.as_real() > param->max.as_real();
        if (below || above) {
            checker.error(path, "the value is outside the bounds of the param");
            continue;
        }
        manifest.params.push_back(ParamSetting{module.name, setting.first, setting.second});
    }
}

void read_params(const Context& context, Checker& checker, const json::Value& root,
                 Manifest& manifest) {
    const json::Value* params = root.find("params");
    if (params == nullptr) {
        return;
    }
    const json::Value* by_module = checker.object(*params, "params");
    if (by_module == nullptr) {
        return;
    }
    for (const auto& module_entry : by_module->members()) {
        const std::string module_path = join_path("params", module_entry.first);
        const ModuleDef* module = context.catalog->find_module(module_entry.first);
        const bool listed = std::find(manifest.modules.begin(), manifest.modules.end(),
                                      module_entry.first) != manifest.modules.end();
        if (module == nullptr || !listed) {
            checker.error(module_path,
                          "\"" + module_entry.first + "\" is not one of the manifest's modules");
            continue;
        }
        if (const json::Value* settings = checker.object(module_entry.second, module_path);
            settings != nullptr) {
            read_module_params(checker, *module, *settings, module_path, manifest);
        }
    }
}

/// A list of file paths in the manifest, each checked to stay inside the game.
std::vector<std::string> read_file_list(Checker& checker, const json::Value& root,
                                        const char* key) {
    std::vector<std::string> files = checker.texts(root, key, "");
    for (std::size_t i = 0; i < files.size(); ++i) {
        if (!is_safe_relative(files[i])) {
            checker.error(index_path(key, i),
                          "\"" + files[i] +
                              "\" must be a relative path inside the game's directory");
            files[i].clear();
        }
    }
    files.erase(std::remove(files.begin(), files.end(), std::string()), files.end());
    return files;
}

/// The optional "input": the path of the file that binds keys to actions.
void read_input_file(Checker& checker, const json::Value& root, Manifest& manifest) {
    std::string path;
    if (!checker.text(root, "input", "", false, path) || path.empty()) {
        return;
    }
    if (!is_safe_relative(path)) {
        checker.error("input",
                      "\"" + path + "\" must be a relative path inside the game's directory");
        return;
    }
    manifest.input_file = path;
}

void read_input_map(const Context& context, const std::string& manifest_path, Game& game) {
    if (game.manifest.input_file.empty()) {
        return;
    }
    const std::string path = context.directory + game.manifest.input_file;
    const std::optional<std::string> text = (*context.read)(path);
    if (!text) {
        context.diagnostics->push_back(
            Diagnostic{manifest_path, "input", "cannot read the file \"" + path + "\""});
        return;
    }
    platform::InputMapResult result = platform::parse_input_map(*text, path);
    for (platform::InputProblem& problem : result.problems) {
        context.diagnostics->push_back(Diagnostic{std::move(problem.file), std::move(problem.path),
                                                  std::move(problem.message)});
    }
    game.input = std::move(result.map);
}

/// The optional "lists": named lists of names that components refer to
/// ("ref" and "ref_set" fields), such as item kinds, categories or actions.
void read_lists(Checker& checker, const json::Value& root, Manifest& manifest) {
    const json::Value* lists = root.find("lists");
    if (lists == nullptr || checker.object(*lists, "lists") == nullptr) {
        return;
    }
    for (const auto& member : lists->members()) {
        const std::string path = join_path("lists", member.first);
        if (!is_snake(member.first)) {
            checker.error(path, "a list name must be lower_snake_case");
        } else if (member.first == "atlas" || member.first == "string" || member.first == "field" ||
                   member.first == "prefab" || member.first == "model" ||
                   member.first == "model_animation" || member.first == "model_socket") {
            checker.error(path, "the " + member.first + " list is built by the engine from " +
                                    built_in_source(member.first));
        }
        std::vector<std::string> names;
        if (!member.second.is_array()) {
            checker.error(path, "expected an array of names, found " + describe(member.second));
            continue;
        }
        for (std::size_t i = 0; i < member.second.items().size(); ++i) {
            const json::Value& item = member.second.items()[i];
            const std::string item_path = index_path(path, i);
            if (!item.is_string() || !is_snake(item.as_string())) {
                checker.error(item_path, "a name must be a lower_snake_case string");
            } else if (std::find(names.begin(), names.end(), item.as_string()) != names.end()) {
                checker.error(item_path, "\"" + item.as_string() + "\" is already in this list");
            } else {
                names.push_back(item.as_string());
            }
        }
        manifest.lists.emplace_back(member.first, std::move(names));
    }
}

/// "1.2.3": three numbers separated by dots.
bool is_version(std::string_view text) {
    int dots = 0;
    bool digit_before = false;
    for (const char c : text) {
        if (c >= '0' && c <= '9') {
            digit_before = true;
        } else if (c == '.' && digit_before && dots < 2) {
            ++dots;
            digit_before = false;
        } else {
            return false;
        }
    }
    return dots == 2 && digit_before;
}

/// "ge.games.doodle_jump": at least two lowercase snake_case segments joined by dots.
bool is_package_id(std::string_view text) {
    int segments = 0;
    bool segment_start = true;
    for (const char c : text) {
        if (c == '.') {
            if (segment_start) {
                return false;
            }
            segment_start = true;
        } else if (segment_start) {
            if (c < 'a' || c > 'z') {
                return false;
            }
            segment_start = false;
            ++segments;
        } else {
            const bool allowed = (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_';
            if (!allowed) {
                return false;
            }
        }
    }
    return segments >= 2 && !segment_start;
}

/// The optional `title`, `listed`, `version`, `save_edition`, `id` and `icon`: how the game
/// presents itself.
void read_identity(const Context& context, Checker& checker, const json::Value& root,
                   Manifest& manifest) {
    static_cast<void>(checker.text(root, "title", "", false, manifest.title));
    if (const json::Value* listed = root.find("listed"); listed != nullptr) {
        if (listed->is_bool()) {
            manifest.listed = listed->as_bool();
        } else {
            checker.error("listed", "expected true or false");
        }
    }
    std::string version;
    if (checker.text(root, "version", "", false, version) && !version.empty()) {
        if (is_version(version)) {
            manifest.version = version;
        } else {
            checker.error("version", "\"" + version + "\" must be three numbers like 1.2.3");
        }
    }
    if (const json::Value* edition = root.find("save_edition"); edition != nullptr) {
        if (edition->is_int() && edition->as_int() >= 0 && edition->as_int() <= 1'000'000) {
            manifest.save_edition = static_cast<std::uint32_t>(edition->as_int());
        } else {
            checker.error("save_edition", "expected a whole number from 0 to 1000000");
        }
    }
    if (checker.text(root, "id", "", false, manifest.id) && !manifest.id.empty() &&
        !is_package_id(manifest.id)) {
        checker.error("id", "\"" + manifest.id +
                                "\" must be lowercase names joined by dots, like ge.games.my_game");
        manifest.id.clear();
    }
    std::string icon;
    if (!checker.text(root, "icon", "", false, icon) || icon.empty()) {
        return;
    }
    if (!is_safe_relative(icon)) {
        checker.error("icon",
                      "\"" + icon + "\" must be a relative path inside the game's directory");
        return;
    }
    const std::optional<std::string> image = (*context.read)(context.directory + icon);
    if (!image) {
        checker.error("icon", "cannot read the image \"" + context.directory + icon + "\"");
    } else if (!image->starts_with("\x89PNG\r\n\x1a\n")) {
        checker.error("icon", "\"" + icon + "\" is not a PNG image");
    } else {
        manifest.icon_file = icon;
    }
}

bool read_manifest(const Context& context, Checker& checker, const json::Value& root,
                   Manifest& manifest) {
    const json::Value* object = checker.object(root, "");
    if (object == nullptr) {
        return false;
    }
    checker.reject_unknown(
        *object, "",
        {"$schema",      "schema_version", "name",        "description", "title",   "version",
         "id",           "icon",           "modules",     "simulation",  "window",  "params",
         "lists",        "locale",         "strings",     "atlases",     "prefabs", "scenes",
         "scenarios",    "input",          "start_scene", "settings",    "models",  "grids",
         "save_edition", "listed"});
    if (const json::Value* version = object->find("schema_version"); version == nullptr) {
        checker.error("", "missing required key \"schema_version\"");
    } else if (!version->is_int() || version->as_int() != 1) {
        checker.error("schema_version", "only schema version 1 is supported");
    }
    static_cast<void>(checker.name(*object, "name", "", true, manifest.name));
    static_cast<void>(checker.text(*object, "description", "", false, manifest.description));
    read_identity(context, checker, *object, manifest);
    read_modules(context, checker, *object, manifest);
    read_simulation(checker, *object, manifest);
    read_window(checker, *object, manifest);
    read_params(context, checker, *object, manifest);
    read_lists(checker, *object, manifest);
    manifest.strings_files = read_file_list(checker, *object, "strings");
    static_cast<void>(checker.name(*object, "locale", "", false, manifest.locale));
    manifest.atlas_files = read_file_list(checker, *object, "atlases");
    manifest.model_files = read_file_list(checker, *object, "models");
    manifest.grid_files = read_file_list(checker, *object, "grids");
    manifest.prefab_files = read_file_list(checker, *object, "prefabs");
    manifest.scene_files = read_file_list(checker, *object, "scenes");
    manifest.scenario_files = read_file_list(checker, *object, "scenarios");
    read_input_file(checker, *object, manifest);
    read_settings(checker, *object, manifest);
    static_cast<void>(checker.name(*object, "start_scene", "", true, manifest.start_scene));
    return true;
}

// ---- prefabs and scenes ----------------------------------------------------

/// Largest cell of an atlas: well beyond any sprite, small enough to catch a typo.
constexpr std::int64_t max_cell_size = 4096;

bool read_cell_size(Checker& checker, const json::Value& object, const char* key, int& out) {
    const json::Value* value = object.find(key);
    if (value == nullptr) {
        checker.error("", std::string("missing required key \"") + key + "\"");
        return false;
    }
    if (!value->is_int() || value->as_int() < 1 || value->as_int() > max_cell_size) {
        checker.error(key, "must be a whole number from 1 to " + std::to_string(max_cell_size));
        return false;
    }
    out = static_cast<int>(value->as_int());
    return true;
}

/// The named points of an atlas: {"name": [[x, y], ...], ...}.
void read_points(Checker& checker, const json::Value& points, AtlasData& atlas) {
    if (!points.is_object()) {
        checker.error("points", "must be an object: a name, then a point [x, y] for each cell");
        return;
    }
    for (const auto& [name, cells] : points.members()) {
        const std::string path = "points." + name;
        if (!cells.is_array()) {
            checker.error(path, "must be a list of points [x, y], one for each cell");
            continue;
        }
        std::vector<std::pair<float, float>> made;
        for (const json::Value& point : cells.items()) {
            const bool pair = point.is_array() && point.items().size() == 2U &&
                              point.items()[0].is_number() && point.items()[1].is_number();
            if (!pair) {
                checker.error(path, "each point is [x, y]: two numbers");
                break;
            }
            made.emplace_back(static_cast<float>(point.items()[0].as_real()),
                              static_cast<float>(point.items()[1].as_real()));
        }
        atlas.points.emplace_back(name, std::move(made));
    }
}

/// The widths of the letters of a font: one number for each of its glyphs.
void read_advances(Checker& checker, const json::Value& advances, AtlasData& atlas) {
    const char* const wanted = "must be a list of widths in pixels, one for each of the glyphs";
    if (!advances.is_array() || advances.items().size() != app::decode_utf8(atlas.glyphs).size()) {
        checker.error("advances", wanted);
        return;
    }
    for (const json::Value& advance : advances.items()) {
        if (!advance.is_number() || advance.as_real() < 0.0) {
            checker.error("advances", wanted);
            return;
        }
        atlas.advances.push_back(static_cast<float>(advance.as_real()));
    }
}

std::optional<AtlasData> read_atlas(const Context& context, const std::string& file,
                                    const json::Value& root) {
    Checker checker(file, *context.diagnostics);
    const json::Value* object = checker.object(root, "");
    if (object == nullptr) {
        return std::nullopt;
    }
    checker.reject_unknown(*object, "",
                           {"$schema", "schema_version", "name", "image", "cell_width",
                            "cell_height", "glyphs", "advances", "filter", "points"});
    if (const json::Value* version = object->find("schema_version"); version == nullptr) {
        checker.error("", "missing required key \"schema_version\"");
    } else if (!version->is_int() || version->as_int() != 1) {
        checker.error("schema_version", "only schema version 1 is supported");
    }
    AtlasData atlas;
    static_cast<void>(checker.name(*object, "name", "", true, atlas.name));
    std::string image;
    if (checker.text(*object, "image", "", true, image)) {
        if (!is_safe_relative(image)) {
            checker.error("image",
                          "\"" + image + "\" must be a relative path next to the atlas file");
        } else {
            atlas.image = directory_of(file) + image;
            if (!(*context.read)(atlas.image)) {
                checker.error("image", "cannot read the image \"" + atlas.image + "\"");
            }
        }
    }
    static_cast<void>(read_cell_size(checker, *object, "cell_width", atlas.cell_width));
    static_cast<void>(read_cell_size(checker, *object, "cell_height", atlas.cell_height));
    static_cast<void>(checker.text(*object, "glyphs", "", false, atlas.glyphs));
    if (const json::Value* advances = object->find("advances"); advances != nullptr) {
        read_advances(checker, *advances, atlas);
    }
    std::string filter;
    if (checker.text(*object, "filter", "", false, filter)) {
        if (filter == "linear") {
            atlas.smooth = true;
        } else if (filter != "nearest") {
            checker.error("filter", "must be \"nearest\" (sharp pixels, the default) or "
                                    "\"linear\" (smoothed)");
        }
    }
    if (const json::Value* points = object->find("points"); points != nullptr) {
        read_points(checker, *points, atlas);
    }
    return atlas;
}

/// A row of a grid added to it: as many numbers as the first row.
bool read_grid_row(Checker& checker, const json::Value& row, const std::string& path,
                   app::NumberGrid& grid) {
    const bool numbers =
        row.is_array() && std::ranges::all_of(row.items(), [](const json::Value& value) {
            return value.is_number();
        });
    if (!numbers || row.items().empty() ||
        (grid.columns != 0U && row.items().size() != grid.columns)) {
        checker.error(path, "each row is a list of numbers, as many in every row");
        return false;
    }
    grid.columns = row.items().size();
    grid.rows += 1U;
    for (const json::Value& value : row.items()) {
        grid.values.push_back(static_cast<float>(value.as_real()));
    }
    return true;
}

/// A table of numbers: {"name": ..., "rows": [[1, 2.5, ...], ...]}.
std::optional<app::NumberGrid> read_grid(const Context& context, const std::string& file,
                                         const json::Value& root) {
    Checker checker(file, *context.diagnostics);
    const json::Value* object = checker.object(root, "");
    if (object == nullptr) {
        return std::nullopt;
    }
    checker.reject_unknown(*object, "", {"$schema", "schema_version", "name", "rows"});
    if (const json::Value* version = object->find("schema_version"); version == nullptr) {
        checker.error("", "missing required key \"schema_version\"");
    } else if (!version->is_int() || version->as_int() != 1) {
        checker.error("schema_version", "only schema version 1 is supported");
    }
    app::NumberGrid grid;
    static_cast<void>(checker.name(*object, "name", "", true, grid.name));
    const json::Value* rows = object->find("rows");
    if (rows == nullptr || !rows->is_array() || rows->items().empty()) {
        checker.error("rows", "must be a list of rows, each a list of numbers");
        return grid;
    }
    for (std::size_t i = 0; i < rows->items().size(); i += 1U) {
        if (!read_grid_row(checker, rows->items()[i], index_path("rows", i), grid)) {
            break;
        }
    }
    return grid;
}

/// A key of the words table: lowercase letters, digits, underscores and dots
/// ("menu.start"), so that it reads well in a game file.
bool is_string_key(std::string_view key) {
    return !key.empty() && std::all_of(key.begin(), key.end(), [](char c) {
        return (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_' || c == '.';
    });
}

std::optional<StringsData> read_strings(const Context& context, const std::string& file,
                                        const json::Value& root) {
    Checker checker(file, *context.diagnostics);
    const json::Value* object = checker.object(root, "");
    if (object == nullptr) {
        return std::nullopt;
    }
    checker.reject_unknown(*object, "", {"$schema", "schema_version", "locale", "entries"});
    if (const json::Value* version = object->find("schema_version"); version == nullptr) {
        checker.error("", "missing required key \"schema_version\"");
    } else if (!version->is_int() || version->as_int() != 1) {
        checker.error("schema_version", "only schema version 1 is supported");
    }
    StringsData data;
    static_cast<void>(checker.name(*object, "locale", "", true, data.locale));
    const json::Value* entries = object->find("entries");
    if (entries == nullptr) {
        checker.error("", "missing required key \"entries\"");
        return data;
    }
    if (checker.object(*entries, "entries") == nullptr) {
        return data;
    }
    for (const auto& member : entries->members()) {
        const std::string path = join_path("entries", member.first);
        if (!is_string_key(member.first)) {
            checker.error(path, "a key must be lowercase letters, digits, underscores and dots");
        } else if (!member.second.is_string()) {
            checker.error(path, "expected text, found " + describe(member.second));
        } else {
            data.entries.emplace_back(member.first, member.second.as_string());
        }
    }
    return data;
}

/// Every language must have the same keys as the first one, so that a text
/// never goes missing when the language changes; the locale must exist.
void check_strings(const Context& context, const Game& game,
                   const std::vector<std::string>& files) {
    if (game.strings.empty()) {
        return;
    }
    const StringsData& first = game.strings.front();
    for (std::size_t i = 1; i < game.strings.size(); ++i) {
        Checker checker(files[i], *context.diagnostics);
        const StringsData& other = game.strings[i];
        if (other.locale == first.locale) {
            checker.error("locale",
                          "another file already is the language \"" + other.locale + "\"");
        }
        std::vector<std::string> keys;
        keys.reserve(other.entries.size());
        for (const auto& entry : other.entries) {
            keys.push_back(entry.first);
        }
        for (const auto& entry : first.entries) {
            if (std::find(keys.begin(), keys.end(), entry.first) == keys.end()) {
                checker.error("entries", "missing the key \"" + entry.first + "\" that " +
                                             first.locale + " has");
            }
        }
        const std::vector<std::string> expected = game.ref_names("string");
        for (const std::string& key : keys) {
            if (std::find(expected.begin(), expected.end(), key) == expected.end()) {
                checker.error(join_path("entries", key),
                              "this key is not in " + first.locale + suggestion(key, expected));
            }
        }
    }
    const Manifest& manifest = game.manifest;
    if (!manifest.locale.empty() && std::none_of(game.strings.begin(), game.strings.end(),
                                                 [&manifest](const StringsData& data) {
                                                     return data.locale == manifest.locale;
                                                 })) {
        std::vector<std::string> locales;
        locales.reserve(game.strings.size());
        for (const StringsData& data : game.strings) {
            locales.push_back(data.locale);
        }
        Checker checker("game.json", *context.diagnostics);
        checker.error("locale", "no strings file is the language \"" + manifest.locale + "\"" +
                                    suggestion(manifest.locale, locales) +
                                    " (expected one of: " + join(locales) + ")");
    }
}

/// The names in the scene or prefab files, read without reporting problems (the
/// files are read and checked properly later).
std::vector<std::string> names_ahead(const Context& context,
                                     const std::vector<std::string>& files) {
    std::vector<std::string> names;
    for (const std::string& file : files) {
        const std::optional<std::string> text = (*context.read)(context.directory + file);
        if (!text) {
            continue;
        }
        const json::ParseResult parsed = json::parse(*text, json::relaxed);
        const json::Value* name = parsed.ok() ? parsed.value.find("name") : nullptr;
        if (name != nullptr && name->is_string()) {
            names.push_back(name->as_string());
        }
    }
    return names;
}

std::optional<PrefabData> read_prefab(const Context& context, const std::string& file,
                                      const json::Value& root) {
    Checker checker(file, *context.diagnostics);
    const json::Value* object = checker.object(root, "");
    if (object == nullptr) {
        return std::nullopt;
    }
    checker.reject_unknown(*object, "",
                           {"$schema", "schema_version", "name", "extends", "components", "parts"});
    if (const json::Value* version = object->find("schema_version"); version == nullptr) {
        checker.error("", "missing required key \"schema_version\"");
    } else if (!version->is_int() || version->as_int() != 1) {
        checker.error("schema_version", "only schema version 1 is supported");
    }
    PrefabData prefab;
    static_cast<void>(checker.name(*object, "name", "", true, prefab.name));
    static_cast<void>(checker.name(*object, "extends", "", false, prefab.extends));
    if (const json::Value* components = object->find("components"); components != nullptr) {
        prefab.components = read_components(context, checker, *components, "components");
    }
    if (const json::Value* parts = checker.array(*object, "parts", ""); parts != nullptr) {
        for (std::size_t i = 0; i < parts->items().size(); ++i) {
            const std::string path = index_path("parts", i);
            const json::Value* part = checker.object(parts->items()[i], path);
            if (part == nullptr) {
                continue;
            }
            checker.reject_unknown(*part, path, {"name", "components"});
            const json::Value* named = part->find("name");
            prefab.part_names.push_back(named != nullptr && named->is_string() ? named->as_string()
                                                                               : std::string{});
            const json::Value* components = part->find("components");
            prefab.parts.push_back(components == nullptr
                                       ? std::vector<ComponentData>{}
                                       : read_components(context, checker, *components,
                                                         join_path(path, "components")));
        }
    }
    return prefab;
}

void read_entity(const Context& context, Checker& checker, const json::Value& value,
                 const std::string& path, SceneData& scene) {
    const json::Value* object = checker.object(value, path);
    if (object == nullptr) {
        return;
    }
    checker.reject_unknown(*object, path, {"name", "prefab", "components"});
    EntityData entity;
    if (checker.name(*object, "name", path, false, entity.name)) {
        const bool duplicate =
            std::any_of(scene.entities.begin(), scene.entities.end(),
                        [&entity](const EntityData& other) { return other.name == entity.name; });
        if (duplicate) {
            checker.error(join_path(path, "name"),
                          "two entities of the scene are named \"" + entity.name + "\"");
        }
    }
    static_cast<void>(checker.name(*object, "prefab", path, false, entity.prefab));
    if (const json::Value* components = object->find("components"); components != nullptr) {
        entity.components =
            read_components(context, checker, *components, join_path(path, "components"));
    }
    if (entity.prefab.empty() && object->find("components") == nullptr) {
        checker.error(path, R"(an entity needs a "prefab", "components", or both)");
    }
    scene.entities.push_back(std::move(entity));
}

std::optional<SceneData> read_scene(const Context& context, const std::string& file,
                                    const json::Value& root) {
    Checker checker(file, *context.diagnostics);
    const json::Value* object = checker.object(root, "");
    if (object == nullptr) {
        return std::nullopt;
    }
    checker.reject_unknown(*object, "", {"$schema", "schema_version", "name", "entities"});
    if (const json::Value* version = object->find("schema_version"); version == nullptr) {
        checker.error("", "missing required key \"schema_version\"");
    } else if (!version->is_int() || version->as_int() != 1) {
        checker.error("schema_version", "only schema version 1 is supported");
    }
    SceneData scene;
    static_cast<void>(checker.name(*object, "name", "", true, scene.name));
    if (const json::Value* entities = checker.array(*object, "entities", ""); entities != nullptr) {
        for (std::size_t i = 0; i < entities->items().size(); ++i) {
            read_entity(context, checker, entities->items()[i], index_path("entities", i), scene);
        }
    } else if (object->find("entities") == nullptr) {
        checker.error("", "missing required key \"entities\"");
    }
    return scene;
}

/// Unique prefab names, existing `extends` targets, and no loops in the chains.
void check_prefab_links(const Context& context, const Game& game,
                        const std::vector<std::string>& prefab_files) {
    const std::vector<std::string> prefab_names = names_of(game.prefabs);
    std::set<std::string> seen;
    for (std::size_t i = 0; i < game.prefabs.size(); ++i) {
        Checker checker(prefab_files[i], *context.diagnostics);
        const PrefabData& prefab = game.prefabs[i];
        if (!seen.insert(prefab.name).second) {
            checker.error("name", "another prefab is already named \"" + prefab.name + "\"");
        }
        if (prefab.extends.empty()) {
            continue;
        }
        if (game.find_prefab(prefab.extends) == nullptr) {
            checker.error("extends", "unknown prefab \"" + prefab.extends + "\"" +
                                         suggestion(prefab.extends, prefab_names));
            continue;
        }
        // Follow the chain; more steps than prefabs means it loops.
        const PrefabData* step = &prefab;
        for (std::size_t hops = 0; step != nullptr && !step->extends.empty(); ++hops) {
            if (hops > game.prefabs.size()) {
                checker.error("extends", "the prefab chain of \"" + prefab.name + "\" loops");
                break;
            }
            step = game.find_prefab(step->extends);
        }
    }
}

/// Unique scene names and existing prefabs for every entity.
void check_scene_links(const Context& context, const Game& game,
                       const std::vector<std::string>& scene_files) {
    const std::vector<std::string> prefab_names = names_of(game.prefabs);
    std::set<std::string> seen;
    for (std::size_t i = 0; i < game.scenes.size(); ++i) {
        Checker checker(scene_files[i], *context.diagnostics);
        const SceneData& scene = game.scenes[i];
        if (!seen.insert(scene.name).second) {
            checker.error("name", "another scene is already named \"" + scene.name + "\"");
        }
        for (std::size_t e = 0; e < scene.entities.size(); ++e) {
            const std::string& prefab = scene.entities[e].prefab;
            if (!prefab.empty() && game.find_prefab(prefab) == nullptr) {
                checker.error(join_path(index_path("entities", e), "prefab"),
                              "unknown prefab \"" + prefab + "\"" +
                                  suggestion(prefab, prefab_names));
            }
        }
    }
}

/// Checks what spans files: unique names, existing prefabs, no prefab cycles,
/// an existing start scene.
void check_links(const Context& context, const Game& game,
                 const std::vector<std::string>& prefab_files,
                 const std::vector<std::string>& scene_files, const std::string& manifest_path) {
    check_prefab_links(context, game, prefab_files);
    check_scene_links(context, game, scene_files);
    if (!game.manifest.start_scene.empty() &&
        game.find_scene(game.manifest.start_scene) == nullptr) {
        Checker checker(manifest_path, *context.diagnostics);
        checker.error("start_scene",
                      "no scene is named \"" + game.manifest.start_scene + "\"" +
                          suggestion(game.manifest.start_scene, names_of(game.scenes)));
    }
}

} // namespace

const PrefabData* Game::find_prefab(std::string_view name) const {
    const auto found =
        std::find_if(prefabs.begin(), prefabs.end(),
                     [name](const PrefabData& prefab) { return prefab.name == name; });
    return found == prefabs.end() ? nullptr : &*found;
}

const SceneData* Game::find_scene(std::string_view name) const {
    const auto found = std::find_if(scenes.begin(), scenes.end(),
                                    [name](const SceneData& scene) { return scene.name == name; });
    return found == scenes.end() ? nullptr : &*found;
}

const ScenarioData* Game::find_scenario(std::string_view name) const {
    const auto found =
        std::find_if(scenarios.begin(), scenarios.end(),
                     [name](const ScenarioData& scenario) { return scenario.name == name; });
    return found == scenarios.end() ? nullptr : &*found;
}

const StringsData* Game::active_strings() const {
    if (strings.empty()) {
        return nullptr;
    }
    const auto found =
        std::find_if(strings.begin(), strings.end(),
                     [this](const StringsData& data) { return data.locale == manifest.locale; });
    return found == strings.end() ? &strings.front() : &*found;
}

namespace {

/// "module.Component.field" for every field of the listed modules, sorted.
/// `app::FieldTable` has the same names in the same order.
std::vector<std::string> field_names(const Catalog& catalog,
                                     const std::vector<std::string>& modules) {
    std::vector<std::string> names;
    for (const std::string& module : modules) {
        const ModuleDef* def = catalog.find_module(module);
        if (def == nullptr) {
            continue;
        }
        for (const ComponentDef& component : def->components) {
            for (const FieldDef& field : component.fields) {
                names.push_back(module + "." + component.name + "." + field.name);
            }
        }
    }
    std::sort(names.begin(), names.end());
    return names;
}

/// The actions of the manifest's own list, then those the input file binds.
std::vector<std::string> action_names(const Game& game) {
    std::vector<std::string> names;
    for (const auto& list : game.manifest.lists) {
        if (list.first == "action") {
            names = list.second;
        }
    }
    for (const platform::Binding& binding : game.input.bindings()) {
        if (std::find(names.begin(), names.end(), binding.action) == names.end()) {
            names.push_back(binding.action);
        }
    }
    return names;
}

/// The keys of the first strings file: they name the game's texts.
std::vector<std::string> string_keys(const Game& game) {
    std::vector<std::string> names;
    if (!game.strings.empty()) {
        names.reserve(game.strings.front().entries.size());
        for (const auto& entry : game.strings.front().entries) {
            names.push_back(entry.first);
        }
    }
    return names;
}

} // namespace

namespace {

/// The names of the items `items` of every model of the game, each once, in the order they are
/// met: a field that names an animation or a socket holds the same number whatever the model.
template <typename Item>
std::vector<std::string> names_in_models(const std::vector<ModelFile>& models,
                                         std::vector<Item> app::ModelData::*items) {
    std::vector<std::string> names;
    for (const ModelFile& model : models) {
        if (model.data == nullptr) {
            continue;
        }
        for (const Item& item : (*model.data).*items) {
            if (std::ranges::find(names, item.name) == names.end()) {
                names.push_back(item.name);
            }
        }
    }
    return names;
}

} // namespace

std::vector<std::string> Game::ref_names(std::string_view ref) const {
    if (ref == "atlas") {
        return detail::names_of(atlases);
    }
    if (ref == "model") {
        return detail::names_of(models);
    }
    if (ref == "model_animation") {
        return names_in_models(models, &app::ModelData::animations);
    }
    if (ref == "model_socket") {
        return names_in_models(models, &app::ModelData::sockets);
    }
    if (ref == "grid") {
        // The tables first (NumberGrids holds them by this index), then the boards the manifest
        // names.
        std::vector<std::string> names = detail::names_of(grids);
        for (const auto& [list, items] : manifest.lists) {
            for (const std::string& name : items) {
                if (list == ref && std::ranges::find(names, name) == names.end()) {
                    names.push_back(name);
                }
            }
        }
        return names;
    }
    if (ref == "scene") {
        return detail::names_of(scenes);
    }
    if (ref == "prefab") {
        return detail::names_of(prefabs);
    }
    if (ref == "action") {
        return action_names(*this);
    }
    if (ref == "string") {
        return string_keys(*this);
    }
    if (ref == "field") {
        return fields;
    }
    for (const auto& list : manifest.lists) {
        if (list.first == ref) {
            return list.second;
        }
    }
    return {};
}

namespace {

/// Reads every file the manifest lists under `key`; `read` turns the JSON into
/// data (or null after reporting), `keep` stores it. Returns the paths of the
/// files that gave data, in the order `keep` received them.
template <typename Data, typename Read, typename Keep>
std::vector<std::string> read_listed(Context& context, const std::string& manifest_path,
                                     const char* key, const std::vector<std::string>& files,
                                     Read read, Keep keep) {
    std::vector<std::string> paths;
    for (std::size_t i = 0; i < files.size(); ++i) {
        const std::string path = context.directory + files[i];
        const std::optional<json::Value> json =
            read_json(context, path, manifest_path, index_path(key, i));
        if (!json) {
            continue;
        }
        if (std::optional<Data> data = read(context, path, *json)) {
            keep(path, std::move(*data));
            paths.push_back(path);
        }
    }
    return paths;
}

} // namespace

namespace {

/// A model's name: lower_snake_case, and for its lighter versions, `.lod1` or `.lod2` after it.
bool is_model_name(std::string_view name) {
    for (const std::string_view level : {".lod1", ".lod2"}) {
        if (name.ends_with(level)) {
            name.remove_suffix(level.size());
            break;
        }
    }
    return is_snake(name);
}

/// The names of the game's "model_part" list: the nodes of models that a component may hide.
std::vector<std::string> model_part_names(Context& context, const std::string& manifest_path,
                                          const Game& game) {
    for (const auto& [list, names] : game.manifest.lists) {
        if (list != "model_part") {
            continue;
        }
        if (names.size() > 64U) {
            context.diagnostics->push_back(Diagnostic{manifest_path, "lists.model_part",
                                                      "at most 64 parts of models are switched"});
        }
        return names;
    }
    return {};
}

/// The manifest's "models": each `.glb` read once, named after its file.
void read_models(Context& context, const std::string& manifest_path, Game& game) {
    const std::vector<std::string> switched = model_part_names(context, manifest_path, game);
    for (std::size_t i = 0; i < game.manifest.model_files.size(); ++i) {
        const std::string& file = game.manifest.model_files[i];
        const std::string where = index_path("models", i);
        const std::size_t slash = file.find_last_of('/');
        const std::size_t start = slash == std::string::npos ? 0U : slash + 1U;
        const std::size_t dot = file.rfind('.');
        const bool glb = dot != std::string::npos && dot > start && file.substr(dot) == ".glb";
        ModelFile model{glb ? file.substr(start, dot - start) : std::string(),
                        context.directory + file, nullptr};
        if (!glb || !is_model_name(model.name)) {
            context.diagnostics->push_back(Diagnostic{
                manifest_path, where,
                "\"" + file +
                    "\" must be a .glb file whose name is lower_snake_case (then .lod1 or "
                    ".lod2 for a lighter version): the name is the model's"});
            continue;
        }
        if (std::any_of(game.models.begin(), game.models.end(),
                        [&model](const ModelFile& other) { return other.name == model.name; })) {
            context.diagnostics->push_back(
                Diagnostic{manifest_path, where, "two models are named \"" + model.name + "\""});
            continue;
        }
        const std::optional<std::string> bytes = (*context.read)(model.path);
        if (!bytes) {
            context.diagnostics->push_back(
                Diagnostic{manifest_path, where, "cannot read the model \"" + model.path + "\""});
            continue;
        }
        std::string error;
        std::optional<app::ModelData> data = read_glb(*bytes, error);
        if (!data) {
            context.diagnostics->push_back(Diagnostic{model.path, "", error});
            continue;
        }
        data->mark_switches(switched);
        model.data = std::make_shared<const app::ModelData>(std::move(*data));
        game.models.push_back(std::move(model));
    }
}

} // namespace

LoadedGame load_game(const std::string& manifest_path, const FileReader& read,
                     const Catalog& catalog) {
    LoadedGame loaded;
    Context context{&read, &catalog, &loaded.diagnostics, directory_of(manifest_path), {}, {}};

    const std::optional<json::Value> root = read_json(context, manifest_path, manifest_path, "");
    if (!root) {
        return loaded;
    }
    Checker manifest_checker(manifest_path, loaded.diagnostics);
    if (!read_manifest(context, manifest_checker, *root, loaded.game.manifest)) {
        return loaded;
    }
    context.modules = loaded.game.manifest.modules;
    loaded.game.fields = field_names(catalog, loaded.game.manifest.modules);

    Game& game = loaded.game;
    read_listed<AtlasData>(
        context, manifest_path, "atlases", game.manifest.atlas_files, read_atlas,
        [&context, &game](const std::string& path, AtlasData atlas) {
            const bool duplicate =
                std::any_of(game.atlases.begin(), game.atlases.end(),
                            [&atlas](const AtlasData& other) { return other.name == atlas.name; });
            if (duplicate) {
                context.diagnostics->push_back(
                    Diagnostic{path, "name", "two atlases are named \"" + atlas.name + "\""});
            }
            game.atlases.push_back(std::move(atlas));
        });
    const std::vector<std::string> strings_files = read_listed<StringsData>(
        context, manifest_path, "strings", game.manifest.strings_files, read_strings,
        [&game](const std::string&, StringsData data) { game.strings.push_back(std::move(data)); });
    check_strings(context, loaded.game, strings_files);
    read_models(context, manifest_path, game);
    static_cast<void>(read_listed<app::NumberGrid>(
        context, manifest_path, "grids", game.manifest.grid_files, read_grid,
        [&context, &game](const std::string& path, app::NumberGrid grid) {
            if (std::ranges::any_of(game.grids, [&grid](const app::NumberGrid& other) {
                    return other.name == grid.name;
                })) {
                context.diagnostics->push_back(
                    Diagnostic{path, "name", "two grids are named \"" + grid.name + "\""});
            }
            game.grids.push_back(std::move(grid));
        }));
    context.refs["atlas"] = loaded.game.ref_names("atlas");
    context.refs["model"] = loaded.game.ref_names("model");
    context.refs["model_animation"] = loaded.game.ref_names("model_animation");
    context.refs["model_socket"] = loaded.game.ref_names("model_socket");
    context.refs["string"] = loaded.game.ref_names("string");
    context.refs["field"] = loaded.game.fields;
    for (const auto& list : loaded.game.manifest.lists) {
        context.refs[list.first] = list.second;
    }
    context.refs["grid"] = loaded.game.ref_names("grid");

    // The actions come from the input file and the manifest's lists; the scenes'
    // names are read ahead, because a prefab may lead to a scene that comes later.
    read_input_map(context, manifest_path, loaded.game);
    context.refs["action"] = loaded.game.ref_names("action");
    context.refs["scene"] = names_ahead(context, loaded.game.manifest.scene_files);
    context.refs["prefab"] = names_ahead(context, loaded.game.manifest.prefab_files);

    const std::vector<std::string> prefab_files = read_listed<PrefabData>(
        context, manifest_path, "prefabs", game.manifest.prefab_files, read_prefab,
        [&game](const std::string&, PrefabData data) { game.prefabs.push_back(std::move(data)); });
    const std::vector<std::string> scene_files = read_listed<SceneData>(
        context, manifest_path, "scenes", game.manifest.scene_files, read_scene,
        [&game](const std::string&, SceneData data) { game.scenes.push_back(std::move(data)); });
    check_links(context, game, prefab_files, scene_files, manifest_path);

    const std::vector<std::string> scenario_files =
        read_listed<ScenarioData>(context, manifest_path, "scenarios", game.manifest.scenario_files,
                                  read_scenario, [&game](const std::string&, ScenarioData data) {
                                      game.scenarios.push_back(std::move(data));
                                  });
    check_scenario_links(context, loaded.game, scenario_files);
    return loaded;
}

std::vector<ComponentData> resolve_components(const Game& game, std::string_view prefab,
                                              const std::vector<ComponentData>& own) {
    // The chain, leaf first, then reversed so the base comes first.
    std::vector<const PrefabData*> chain;
    for (const PrefabData* step = game.find_prefab(prefab);
         step != nullptr && chain.size() <= game.prefabs.size();
         step = game.find_prefab(step->extends)) {
        chain.push_back(step);
    }
    std::reverse(chain.begin(), chain.end());

    std::vector<ComponentData> result;
    const auto merge = [&result](const ComponentData& layer) {
        const auto existing =
            std::find_if(result.begin(), result.end(),
                         [&layer](const ComponentData& item) { return item.name == layer.name; });
        if (existing == result.end()) {
            result.push_back(layer);
            return;
        }
        for (const auto& member : layer.fields.members()) {
            existing->fields.set(member.first, member.second);
        }
    };
    for (const PrefabData* step : chain) {
        for (const ComponentData& component : step->components) {
            merge(component);
        }
    }
    for (const ComponentData& component : own) {
        merge(component);
    }
    return result;
}

} // namespace ge::game
