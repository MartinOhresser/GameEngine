// The basic shapes into a shadow map (ADR 0018): only their depth, seen from the sun.
cbuffer Object : register(b0, space1)
{
    float4x4 light_projection;
    float4x4 model;
};

struct Input
{
    float3 position : TEXCOORD0;
    float3 normal : TEXCOORD1;
};

float4 main(Input input) : SV_Position
{
    return mul(light_projection, mul(model, float4(input.position, 1.0)));
}
