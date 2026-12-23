#pragma once

// The reader of 3D models (ADR 0017): binary glTF 2.0 files (`.glb`), as far as the engine's
// contract goes. Indexed triangles with POSITION and NORMAL (TEXCOORD_0 and COLOR_0 if given),
// metal-roughness materials with their textures, a hierarchy of nodes (flattened: every mesh
// placed where its node puts it), `socket_<name>` nodes, animations of nodes (ADR 0023). Morph
// targets, cameras and lights are ignored; sparse accessors, other primitive modes, external
// buffers and required extensions are refused, with a reason.

#include "ge/app/model.hpp"

#include <optional>
#include <string>
#include <string_view>

namespace ge::game {

/// The model a `.glb` file holds, or nothing with `error` filled.
[[nodiscard]] std::optional<app::ModelData> read_glb(std::string_view bytes, std::string& error);

} // namespace ge::game
