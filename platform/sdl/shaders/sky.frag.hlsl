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
    float covered;
    float3 color = clouded_sky(sky_color(direction), direction, covered);
    // The sun's disc and its glow, when the scene asks for them.
    float towards = saturate(dot(direction, -sun_direction.xyz));
    color += sun_color.rgb * sun_color.w *
             (pow(towards, 1500.0) * 12.0 * (1.0 - covered) + pow(towards, 24.0) * 0.35);
    return written(color, 1.0);
}
