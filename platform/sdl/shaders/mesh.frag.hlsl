#define SHADOW_TEXTURE t0
#define SHADOW_SLOT s0
#include "scene.hlsli"

cbuffer Material : register(b1, space3)
{
    float4 base_color;
    float4 glow; // rgb: light given off; w: 1 when lit
};

struct Input
{
    float4 clip : SV_Position;
    float3 world : TEXCOORD0;
    float3 normal : TEXCOORD1;
};

float4 main(Input input) : SV_Target0
{
    float3 color = base_color.rgb;
    if (glow.w > 0.5) {
        float3 n = normalize(input.normal);
        float3 light = lerp(ambient_ground.rgb, ambient_sky.rgb, n.y * 0.5 + 0.5);
        float facing_sun = max(0.0, dot(n, -sun_direction.xyz));
        if (facing_sun > 0.0) {
            light += sun_color.rgb * sun_direction.w * facing_sun * sun_visibility(input.world, n);
        }
        int count = (int)fog.w;
        for (int i = 0; i < 8; i++) {
            if (i < count) {
                float3 gap = light_position[i].xyz - input.world;
                float distance_to_light = length(gap);
                float reach = saturate(1.0 - distance_to_light / max(light_position[i].w, 0.001));
                float facing = max(0.0, dot(n, gap / max(distance_to_light, 0.0001)));
                light += light_color[i].rgb * reach * reach * (0.25 + 0.75 * facing);
            }
        }
        float3 to_eye = normalize(eye.xyz - input.world);
        float edge = pow(1.0 - saturate(dot(n, to_eye)), 3.0);
        color = color * light + sky_horizon.rgb * edge * fog.z;
    }
    color += glow.rgb;
    return written(fogged(color, input.world), base_color.a);
}
