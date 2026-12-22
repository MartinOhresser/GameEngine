// What every fragment of the 3D world knows about the frame (ADR 0016). The layout matches
// `SceneUniforms` in platform/sdl/src/render3d.cpp: change both together.
cbuffer Scene : register(b0, space3)
{
    float4 sun_direction;  // xyz: where sunlight travels; w: intensity
    float4 sun_color;
    float4 ambient_sky;    // light on what faces up
    float4 ambient_ground; // light on what faces down
    float4 fog_color;
    float4 fog;            // x: start, y: end, z: rim, w: number of lights
    float4 eye;            // xyz: where the view is from
    float4 sky_horizon;
    float4 sky_top;
    float4 sky_bottom;     // w: 1 when the fog takes the colour of the sky behind
    float4x4 inverse_view_projection;
    float4 light_position[8]; // xyz, w: radius
    float4 light_color[8];    // rgb times intensity
};

float3 sky_color(float3 direction)
{
    float up = sqrt(saturate(direction.y));
    float down = sqrt(saturate(-direction.y));
    return lerp(lerp(sky_horizon.rgb, sky_top.rgb, up), sky_bottom.rgb, down);
}

float3 fogged(float3 color, float3 world_position)
{
    float amount = 0.0;
    if (fog.y > fog.x) {
        float distance_to_eye = length(world_position - eye.xyz);
        amount = saturate((distance_to_eye - fog.x) / (fog.y - fog.x));
    }
    float3 far_color = fog_color.rgb;
    if (sky_bottom.w > 0.5) {
        far_color = sky_color(normalize(world_position - eye.xyz));
    }
    return lerp(color, far_color, amount);
}
