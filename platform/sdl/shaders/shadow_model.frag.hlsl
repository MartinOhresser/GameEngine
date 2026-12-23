// What is cut out of a model (glTF MASK: a leaf's outline) casts no shadow either.
Texture2D base_map : register(t0, space2);
SamplerState base_sampler : register(s0, space2);

cbuffer Material : register(b0, space3)
{
    float4 cut; // x: the material's alpha, y: the alpha below which nothing is drawn
};

struct Input
{
    float4 clip : SV_Position;
    float2 uv : TEXCOORD0;
    float alpha : TEXCOORD1;
};

void main(Input input)
{
    if (cut.x * input.alpha * base_map.Sample(base_sampler, input.uv).a < cut.y) {
        discard;
    }
}
