// The surface of the water: a grid around the eye, fine near it and wide at the horizon, moved by
// the waves.
#include "water.hlsli"

Texture2D bottom_map : register(t0, space0);
SamplerState bottom_sampler : register(s0, space0);

cbuffer View : register(b0, space1)
{
    float4x4 view_projection;
    float4 grid;  // xy: the place under the eye (x and z), z: half the size of the grid
    float4 edges; // the lowest x and z of the water, then the highest
    WaterShape water;
};

struct Output
{
    float4 clip : SV_Position;
    float3 world : TEXCOORD0;
    float2 rest : TEXCOORD1;
};

// xy: a place of the grid from -1 to 1; z: how wide its cells are there.
Output main(float3 place : TEXCOORD0)
{
    Output output;
    float2 rest = clamp(grid.xy + place.xy * grid.z, edges.xy, edges.zw);
    float deep = deep_at(water, bottom_map, bottom_sampler, rest);
    float3 shift = wave_shift(water, rest, share_at(water, deep), place.z * grid.z);
    output.rest = rest;
    output.world = float3(rest.x, water.surface.x, rest.y) + shift;
    output.clip = mul(view_projection, float4(output.world, 1.0));
    return output;
}
