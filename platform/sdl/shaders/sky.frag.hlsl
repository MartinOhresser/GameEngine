#include "scene.hlsli"

struct Input
{
    float4 clip : SV_Position;
    float2 screen : TEXCOORD0;
};

float4 main(Input input) : SV_Target0
{
    // From the near plane to the far one: right with or without perspective.
    float4 near_point = mul(inverse_view_projection, float4(input.screen, 0.0, 1.0));
    float4 far_point = mul(inverse_view_projection, float4(input.screen, 1.0, 1.0));
    float3 direction = normalize(far_point.xyz / far_point.w - near_point.xyz / near_point.w);
    return float4(sky_color(direction), 1.0);
}
