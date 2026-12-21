// A triangle that covers the whole screen, behind everything: the sky.
struct Output
{
    float4 clip : SV_Position;
    float2 screen : TEXCOORD0;
};

Output main(uint id : SV_VertexID)
{
    Output output;
    float2 corner = float2((id << 1) & 2, id & 2);
    output.screen = corner * 2.0 - 1.0;
    output.clip = float4(output.screen, 0.0, 1.0);
    return output;
}
