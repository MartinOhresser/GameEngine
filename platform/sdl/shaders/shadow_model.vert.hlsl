// The copies of a model into a shadow map (ADR 0018), placed as model.vert.hlsl places them.
cbuffer View : register(b0, space1)
{
    float4x4 light_projection;
};

struct Input
{
    float3 position : TEXCOORD0;
    float3 normal : TEXCOORD1;
    float2 uv : TEXCOORD2;
    float4 color : TEXCOORD3;
    float4 place0 : TEXCOORD4;
    float4 place1 : TEXCOORD5;
    float4 place2 : TEXCOORD6;
    float4 place3 : TEXCOORD7;
    float4 turn0 : TEXCOORD8;
    float4 turn1 : TEXCOORD9;
    float4 turn2 : TEXCOORD10;
    float4 tint : TEXCOORD11;
};

struct Output
{
    float4 clip : SV_Position;
    float2 uv : TEXCOORD0;
    float alpha : TEXCOORD1;
};

Output main(Input input)
{
    Output output;
    float3 p = input.position;
    float3 world = input.place0.xyz * p.x + input.place1.xyz * p.y + input.place2.xyz * p.z +
                   input.place3.xyz;
    output.clip = mul(light_projection, float4(world, 1.0));
    output.uv = input.uv;
    output.alpha = input.color.a;
    return output;
}
