// The finished picture (ADR 0018). The film image: the light of the scene and its glow, at the
// exposure, through the film curve of ACES (three.js's fit), written as screen colours. Without
// it the scene holds screen colours already. Both are then graded. The processor's fallback does
// the same with ge/app/tone.hpp.
Texture2D scene_light : register(t0, space2);
SamplerState scene_sampler : register(s0, space2);
Texture2D bloom_light : register(t1, space2);
SamplerState bloom_sampler : register(s1, space2);

cbuffer Picture : register(b0, space3)
{
    float4 tone;  // x: exposure, y: bloom strength, z: saturation, w: contrast
    float4 gain;  // rgb: multiplies each channel; w: 1 for the film image
};

struct Input
{
    float4 clip : SV_Position;
    float2 screen : TEXCOORD0;
};

float3 fit(float3 v)
{
    float3 a = v * (v + 0.0245786) - 0.000090537;
    float3 b = v * (0.983729 * v + 0.4329510) + 0.238081;
    return a / b;
}

float3 aces(float3 color)
{
    color *= tone.x / 0.6;
    float3 v = float3(dot(float3(0.59719, 0.35458, 0.04823), color),
                      dot(float3(0.07600, 0.90834, 0.01566), color),
                      dot(float3(0.02840, 0.13383, 0.83777), color));
    v = fit(v);
    return saturate(float3(dot(float3(1.60475, -0.53108, -0.07367), v),
                           dot(float3(-0.10208, 1.10813, -0.00605), v),
                           dot(float3(-0.00327, -0.07276, 1.07602), v)));
}

float3 srgb(float3 c)
{
    float3 low = c * 12.92;
    float3 high = 1.055 * pow(max(c, float3(0.0, 0.0, 0.0)), 1.0 / 2.4) - 0.055;
    return c.r <= 0.0031308 && c.g <= 0.0031308 && c.b <= 0.0031308 ? low : high;
}

float4 main(Input input) : SV_Target0
{
    float2 uv = float2(input.screen.x * 0.5 + 0.5, 0.5 - input.screen.y * 0.5);
    float3 color = scene_light.SampleLevel(scene_sampler, uv, 0.0).rgb;
    float film = step(0.5, gain.w);
    if (film > 0.0) {
        color += bloom_light.SampleLevel(bloom_sampler, uv, 0.0).rgb * tone.y;
        color = srgb(aces(color));
    } else {
        color = saturate(color * tone.x);
    }
    color *= gain.rgb;
    float grey = dot(color, float3(0.2126, 0.7152, 0.0722));
    color = lerp(float3(grey, grey, grey), color, tone.z);
    color = (color - 0.5) * tone.w + 0.5;
    // A touch of noise on the film image, so that slow gradients of the sky show no bands.
    float noise = frac(sin(dot(input.clip.xy, float2(12.9898, 78.233))) * 43758.5453);
    return float4(saturate(color + film * (noise - 0.5) / 255.0), 1.0);
}
