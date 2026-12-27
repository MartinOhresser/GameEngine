add_executable(
  ge_tests
  support/main.cpp
  core/test_hash.cpp
  core/test_height_field.cpp
  core/test_math.cpp
  core/test_math3d.cpp
  core/test_path.cpp
  core/test_random.cpp
  core/test_state.cpp
  core/test_swell.cpp
  core/test_version.cpp
  game/test_animations.cpp
  game/test_atlas.cpp
  game/test_game.cpp
  game/test_gltf.cpp
  game/test_grids.cpp
  game/test_lists.cpp
  game/test_scene_switch.cpp
  game/test_spawn.cpp
  game/test_strings.cpp
  game/test_summary.cpp
  game/test_scenario.cpp
  game/test_schema.cpp
  json/test_json.cpp
  module/test_generate.cpp
  module/test_spec.cpp
  modules/test_example_modules.cpp
  ecs/test_commands.cpp
  ecs/test_entity_allocator.cpp
  ecs/test_events.cpp
  ecs/test_snapshot.cpp
  ecs/test_sparse_set.cpp
  ecs/test_world.cpp
  app/test_app.cpp
  app/test_commands_events.cpp
  app/test_control_label.cpp
  app/test_image3d.cpp
  app/test_input.cpp
  app/test_saved_game_file.cpp
  app/test_snapshot.cpp
  app/test_text.cpp
  app/test_render.cpp
  app/test_determinism.cpp
  app/test_schedule_order.cpp
  app/test_time.cpp
  app/test_plugin_flow.cpp
  platform/test_backend.cpp
  platform/test_input_map.cpp
  platform/test_pad.cpp
  platform/test_settings_loop.cpp)
target_link_libraries(ge_tests PRIVATE ge::app ge::json ge::module ge::game ge::platform)
target_include_directories(ge_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/support")

# Every module is linked, and its own tests (modules/<name>/tests/*.cpp) run
# with the rest: a module cannot be added without a place to test it.
get_property(all_modules GLOBAL PROPERTY GE_ALL_MODULES)
foreach(module_name IN LISTS all_modules)
  target_link_libraries(ge_tests PRIVATE ge::mod::${module_name})
  file(GLOB module_tests CONFIGURE_DEPENDS
       "${PROJECT_SOURCE_DIR}/modules/${module_name}/tests/*.cpp")
  target_sources(ge_tests PRIVATE ${module_tests})
endforeach()
target_compile_definitions(ge_tests PRIVATE GE_EXPECTED_VERSION="${PROJECT_VERSION}")
if(GE_BUILD_TOOLS)
  target_sources(ge_tests PRIVATE tools/test_gectl.cpp tools/test_export.cpp tools/test_export_android.cpp runner/test_runner.cpp runner/test_snapshot_games.cpp)
  target_link_libraries(ge_tests PRIVATE gectl_lib ge::runner)
  target_include_directories(ge_tests PRIVATE "${PROJECT_SOURCE_DIR}/tools/gectl")
  target_compile_definitions(ge_tests PRIVATE GE_SOURCE_DIR="${PROJECT_SOURCE_DIR}")
endif()
ge_target_options(ge_tests)

# The suite runs side by side (`jobs` in CMakePresets.json), as shards and as one test per game.
# Each has a temporary folder of its own, in the build folder: neither another test nor another
# checkout writes there.
function(ge_add_suite_test name environment)
  set(folder "${CMAKE_CURRENT_BINARY_DIR}/tmp/${name}")
  file(MAKE_DIRECTORY "${folder}")
  add_test(NAME ${name} COMMAND ge_tests ${ARGN})
  set_tests_properties(${name} PROPERTIES
    ENVIRONMENT "TMPDIR=${folder};TMP=${folder};TEMP=${folder};${environment}")
endfunction()

set(all_scenarios "the scenarios of every game of the repository")
set(shards 8)
math(EXPR last_shard "${shards} - 1")
foreach(shard RANGE ${last_shard})
  ge_add_suite_test(ge_tests_${shard} "" --skip ${all_scenarios} --shard ${shard}/${shards})
endforeach()

# The scenarios of the games are nearly all of the time: a game each, and a big one in parts.
if(GE_BUILD_TOOLS)
  set(scenarios_per_part 12)
  file(GLOB manifests CONFIGURE_DEPENDS "${PROJECT_SOURCE_DIR}/games/*/game.json")
  foreach(manifest IN LISTS manifests)
    cmake_path(GET manifest PARENT_PATH game_dir)
    cmake_path(GET game_dir FILENAME game)
    file(GLOB scenarios CONFIGURE_DEPENDS "${game_dir}/scenarios/*.json")
    list(LENGTH scenarios count)
    math(EXPR parts "${count} / ${scenarios_per_part} + 1")
    math(EXPR last_part "${parts} - 1")
    foreach(part RANGE ${last_part})
      ge_add_suite_test(scenarios_${game}_${part}
                        "GE_SCENARIO_GAME=${game};GE_SCENARIO_PART=${part}/${parts}"
                        --filter ${all_scenarios})
      # The biggest games start first: the run then ends sooner.
      set_tests_properties(scenarios_${game}_${part} PROPERTIES COST ${count})
    endforeach()
  endforeach()
endif()
