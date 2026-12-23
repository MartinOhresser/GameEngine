// The glow around bright things (ADR 0018), first half: the picture made smaller, step by step.
// The first step keeps only what is brighter than the threshold.
Texture2D source : register(t0, space2);
SamplerState source_sampler : register(s0, space2);

cbuffer Bloom : register(b0, space3)
{
    float4 step; // xy: one texel of the source in uv, z: threshold, w: 1 for the first step
};

struct Input
{
    float4 clip : SV_Position;
    float2 screen : TEXCOORD0;
};

float3 at(float2 uv, float x, float y)
{
    return source.SampleLevel(source_sampler, uv + float2(x, y) * step.xy, 0.0).rgb;
}

float4 main(Input input) : SV_Target0
{
    float2 uv = float2(input.screen.x * 0.5 + 0.5, 0.5 - input.screen.y * 0.5);
    // Thirteen looks, overlapping: nothing bright flickers as it moves.
    float3 color = at(uv, 0.0, 0.0) * 0.125;
    color += (at(uv, -2.0, -2.0) + at(uv, 2.0, -2.0) + at(uv, -2.0, 2.0) + at(uv, 2.0, 2.0)) * 0.03125;
    color += (at(uv, 0.0, -2.0) + at(uv, -2.0, 0.0) + at(uv, 2.0, 0.0) + at(uv, 0.0, 2.0)) * 0.0625;
    color += (at(uv, -1.0, -1.0) + at(uv, 1.0, -1.0) + at(uv, -1.0, 1.0) + at(uv, 1.0, 1.0)) * 0.125;
    if (step.w > 0.5) {
        float brightness = max(color.r, max(color.g, color.b));
        float knee = max(step.z * 0.3, 0.0001);
        float soft = clamp(brightness - step.z + knee, 0.0, 2.0 * knee);
        soft = soft * soft / (4.0 * knee);
        color *= max(soft, brightness - step.z) / max(brightness, 0.0001);
        // One very bright speck must not glow like a lamp.
        color = min(color, float3(12.0, 12.0, 12.0));
    }
    return float4(color, 1.0);
}
