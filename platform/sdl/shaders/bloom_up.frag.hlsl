// The glow, second half: each smaller step is spread and added back onto the larger one.
Texture2D source : register(t0, space2);
SamplerState source_sampler : register(s0, space2);

cbuffer Bloom : register(b0, space3)
{
    float4 step; // xy: one texel of the source in uv, z: how much of it is added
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
    float3 color = at(uv, 0.0, 0.0) * 4.0;
    color += (at(uv, 0.0, -1.0) + at(uv, -1.0, 0.0) + at(uv, 1.0, 0.0) + at(uv, 0.0, 1.0)) * 2.0;
    color += at(uv, -1.0, -1.0) + at(uv, 1.0, -1.0) + at(uv, -1.0, 1.0) + at(uv, 1.0, 1.0);
    return float4(color / 16.0 * step.z, 1.0);
}
