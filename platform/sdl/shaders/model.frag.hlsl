// The matter of the models (ADR 0017): glTF's metal-roughness materials, lit by the sun, the sky
// and the lights of the scene.
#define SHADOW_TEXTURE t2
#define SHADOW_SLOT s2
#include "scene.hlsli"

Texture2D base_map : register(t0, space2);
SamplerState base_sampler : register(s0, space2);
Texture2D surface_map : register(t1, space2);
SamplerState surface_sampler : register(s1, space2);

cbuffer Material : register(b1, space3)
{
    float4 base_color;
    float4 emissive; // rgb: light given off; w: 1 when lit
    float4 surface;  // x: metalness, y: roughness, z: alpha below which nothing is drawn,
                     // w: 1 when the tint of the copy colours it
};

struct Input
{
    float4 clip : SV_Position;
    float3 world : TEXCOORD0;
    float3 normal : TEXCOORD1;
    float2 uv : TEXCOORD2;
    float4 color : TEXCOORD3;
    float3 tint : TEXCOORD4;
    float4 light : TEXCOORD5;
    bool front : SV_IsFrontFace;
};

float4 main(Input input) : SV_Target0
{
    float4 picture = base_map.Sample(base_sampler, input.uv);
    if (mode.x <= 0.5) {
        // The texture is read as light; without the film image the colour stored is wanted.
        float3 low = picture.rgb * 12.92;
        float3 high = 1.055 * pow(max(picture.rgb, 0.0001), 1.0 / 2.4) - 0.055;
        picture.rgb = lerp(low, high, step(0.0031308, picture.rgb));
    }
    float4 albedo = base_color * input.color * picture;
    if (albedo.a < surface.z) {
        discard;
    }
    albedo.rgb *= lerp(float3(1.0, 1.0, 1.0), input.tint, surface.w);
    float4 more = surface_map.Sample(surface_sampler, input.uv);
    float metallic = saturate(surface.x * more.b);
    float roughness = clamp(surface.y * more.g, 0.04, 1.0);
    float3 n = normalize(input.normal);
    if (!input.front) {
        n = -n; // the back of a two-sided leaf faces the other way
    }
    float3 color = albedo.rgb;
    if (emissive.w > 0.5) {
        color = surface_light(albedo.rgb, metallic, roughness, n, input.world);
    }
    color += emissive.rgb + input.light.rgb;
    return written(fogged(color, input.world), input.light.a);
}
