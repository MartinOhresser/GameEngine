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

static const float pi = 3.14159265;

// The light a surface of colour `albedo`, `metallic` and `roughness` sends towards the eye at
// `world`, where it faces `n`: the sky and the ground around, the sun, the point lights, and a rim
// along its outline. Diffuse light is in the units of the basic shapes (mesh.frag.hlsl): colour
// times light. Specular light follows GGX (Trowbridge-Reitz), Smith-Schlick and Schlick's
// Fresnel, as glTF's metal-roughness model asks.
float3 surface_light(float3 albedo, float metallic, float roughness, float3 n, float3 world)
{
    float3 v = normalize(eye.xyz - world);
    float ndv = max(dot(n, v), 0.0001);
    float a = roughness * roughness;
    float a2 = a * a;
    float k = (roughness + 1.0) * (roughness + 1.0) / 8.0;
    float3 f0 = lerp(float3(0.04, 0.04, 0.04), albedo, metallic);
    float3 diffuse = albedo * (1.0 - metallic);

    // Around: the sky above and the ground below, and the sky seen in the surface.
    float3 around = lerp(ambient_ground.rgb, ambient_sky.rgb, n.y * 0.5 + 0.5);
    float3 glance = f0 + (max(float3(1.0 - roughness, 1.0 - roughness, 1.0 - roughness), f0) - f0) *
                             pow(1.0 - ndv, 5.0);
    float3 mirrored = lerp(sky_color(reflect(-v, n)), around, roughness);
    float3 color = diffuse * around * (1.0 - glance) + glance * mirrored;

    // The sun.
    float3 l = -sun_direction.xyz;
    float ndl = saturate(dot(n, l));
    if (ndl > 0.0) {
        float3 h = normalize(l + v);
        float ndh = saturate(dot(n, h));
        float d = ndh * ndh * (a2 - 1.0) + 1.0;
        float distribution = a2 / max(pi * d * d, 0.0001);
        float geometry = (ndl / (ndl * (1.0 - k) + k)) * (ndv / (ndv * (1.0 - k) + k));
        float3 fresnel = f0 + (1.0 - f0) * pow(1.0 - saturate(dot(v, h)), 5.0);
        float3 specular = distribution * geometry * fresnel / max(4.0 * ndl * ndv, 0.0001);
        color += (diffuse * (1.0 - fresnel) + specular * pi) * sun_color.rgb * sun_direction.w * ndl;
    }

    // The point lights.
    int count = (int)fog.w;
    for (int i = 0; i < 8; i++) {
        if (i < count) {
            float3 gap = light_position[i].xyz - world;
            float distance_to_light = length(gap);
            float reach = saturate(1.0 - distance_to_light / max(light_position[i].w, 0.001));
            float facing = max(0.0, dot(n, gap / max(distance_to_light, 0.0001)));
            color += diffuse * light_color[i].rgb * reach * reach * (0.25 + 0.75 * facing);
        }
    }

    float edge = pow(1.0 - saturate(ndv), 3.0);
    return color + sky_horizon.rgb * edge * fog.z;
}
