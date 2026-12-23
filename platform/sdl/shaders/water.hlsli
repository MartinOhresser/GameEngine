// The water of the 3D world, as both of its shaders know it. `ge::Swell` (ge/core/swell.hpp) does
// the same sum of waves, for what floats: change both together. The layout matches
// `WaterUniforms` in platform/sdl/src/render3d_water.cpp.
struct WaterShape
{
    float4 waves[4];  // xy: the way a wave goes (x and z), z: its number, w: its height
    float4 phases;    // where each wave is in its cycle
    float4 surface;   // x: height of the still water, y: sharpness of the crests, z: the depth from
                      // which the waves are whole, w: seconds the small waves have moved
    float4 bottom;    // xy: first corner of the relief (x and z), zw: 1 / its size
    float4 bottom_map; // xy: 1 less a texel, z: how much higher the water is than when the map
                       // was made; all 0 without a relief
};

// How deep the still water is over the place `at` (x and z): very, where there is no relief.
// The map holds depths, not heights: they are exact near the shore, wherever the water is.
float deep_at(WaterShape water, Texture2D map, SamplerState map_sampler, float2 at)
{
    float2 share = (at - water.bottom.xy) * water.bottom.zw;
    float2 uv = 0.5 * (1.0 - water.bottom_map.xy) + share * water.bottom_map.xy;
    float deep = map.SampleLevel(map_sampler, uv, 0.0).r + water.bottom_map.z;
    bool inside = water.bottom_map.x > 0.0 && all(share >= 0.0) && all(share <= 1.0);
    return inside ? deep : 1000.0;
}

// The share of the waves left where the still water is this deep.
float share_at(WaterShape water, float deep)
{
    return smoothstep(0.0, water.surface.z, deep);
}

// Where a point of the still surface is now, from its place at rest. A wave that the grid, whose
// cells are `cell` wide there, is too coarse for is left out: it is only seen in the light.
float3 wave_shift(WaterShape water, float2 rest, float share, float cell)
{
    float3 sum = float3(0.0, 0.0, 0.0);
    for (int i = 0; i < 4; i++) {
        float4 wave = water.waves[i];
        float angle = wave.z * dot(wave.xy, rest) - water.phases[i];
        float height = wave.w * (1.0 - smoothstep(0.7, 1.6, wave.z * cell));
        float aside = water.surface.y * height * cos(angle);
        sum += float3(wave.x * aside, height * sin(angle), wave.y * aside);
    }
    return sum * share;
}

// The direction the waves face at a place at rest. A wave shorter than a few pixels (`footprint`
// units each) is left out: it would only sparkle.
float3 wave_normal(WaterShape water, float2 rest, float share, float footprint)
{
    float3 sum = float3(0.0, 1.0, 0.0);
    for (int i = 0; i < 4; i++) {
        float4 wave = water.waves[i];
        float angle = wave.z * dot(wave.xy, rest) - water.phases[i];
        float seen = 1.0 - smoothstep(0.6, 2.5, wave.z * footprint);
        float slope = wave.z * wave.w * share * seen;
        sum += float3(-wave.x * slope * cos(angle), -water.surface.y * slope * sin(angle),
                      -wave.y * slope * cos(angle));
    }
    return normalize(sum);
}
