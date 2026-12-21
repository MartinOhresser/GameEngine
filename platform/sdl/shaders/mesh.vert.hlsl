// The basic shapes of the 3D world: placed by their model matrix, seen through the view.
cbuffer Object : register(b0, space1)
{
    float4x4 view_projection;
    float4x4 model;
    float4x4 normal_matrix;
};

struct Input
{
    float3 position : TEXCOORD0;
    float3 normal : TEXCOORD1;
};

struct Output
{
    float4 clip : SV_Position;
    float3 world : TEXCOORD0;
    float3 normal : TEXCOORD1;
};

Output main(Input input)
{
    Output output;
    float4 world = mul(model, float4(input.position, 1.0));
    output.world = world.xyz;
    output.normal = mul(normal_matrix, float4(input.normal, 0.0)).xyz;
    output.clip = mul(view_projection, world);
    return output;
}
