// The models of the 3D world (ADR 0017): every copy of a model in one drawing, each placed by its
// own matrix and tinted by its own colour (an instance of the second vertex buffer).
cbuffer View : register(b0, space1)
{
    float4x4 view_projection;
};

struct Input
{
    float3 position : TEXCOORD0;
    float3 normal : TEXCOORD1;
    float2 uv : TEXCOORD2;
    float4 color : TEXCOORD3;
    // The copy: its placing matrix by columns, the matrix of its normals, its tint.
    float4 place0 : TEXCOORD4;
    float4 place1 : TEXCOORD5;
    float4 place2 : TEXCOORD6;
    float4 place3 : TEXCOORD7;
    float4 turn0 : TEXCOORD8;
    float4 turn1 : TEXCOORD9;
    float4 turn2 : TEXCOORD10;
    float4 tint : TEXCOORD11;
    float4 light : TEXCOORD12; // rgb: light given off; w: opacity
};

struct Output
{
    float4 clip : SV_Position;
    float3 world : TEXCOORD0;
    float3 normal : TEXCOORD1;
    float2 uv : TEXCOORD2;
    float4 color : TEXCOORD3;
    float3 tint : TEXCOORD4;
    float4 light : TEXCOORD5;
};

Output main(Input input)
{
    Output output;
    float3 p = input.position;
    float3 n = input.normal;
    float3 world = input.place0.xyz * p.x + input.place1.xyz * p.y + input.place2.xyz * p.z +
                   input.place3.xyz;
    output.world = world;
    output.normal = input.turn0.xyz * n.x + input.turn1.xyz * n.y + input.turn2.xyz * n.z;
    output.uv = input.uv;
    output.color = input.color;
    output.tint = input.tint.rgb;
    output.light = input.light;
    output.clip = mul(view_projection, float4(world, 1.0));
    return output;
}
