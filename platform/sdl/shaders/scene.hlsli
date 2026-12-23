// What every fragment of the 3D world knows about the frame (ADR 0016 and 0018). The layout
// matches `SceneUniforms` in platform/sdl/src/render3d.cpp: change both together. With the film
// image every colour here, and every light, is linear, and final.frag.hlsl makes screen colours
// of them; without it they are screen colours already.
cbuffer Scene : register(b0, space3)
{
    float4 sun_direction;  // xyz: where sunlight travels; w: intensity
    float4 sun_color;      // w: how bright the sun's disc shows in the sky (0: none)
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
    float4x4 shadow_matrix[4]; // world to the shadow atlas: xy its uv, z the depth from the sun
    float4 shadow_splits;      // how far from the eye each cascade reaches
    float4 shadow_texels;      // the world units one texel of each cascade covers
    float4 shadow;             // x: cascades (0: no shadow), y, z: the softness in uv, w: reach
    float4 view_forward;       // xyz: where the view looks
    float4 cloud_color;        // w: how much of the sky the clouds cover (0: none)
    float4 cloud_shape;        // x: their size, y: how far they have drifted
    float4 mode;               // x: 1 for the film image
};

// What a fragment writes: light for the film curve, or a screen colour, cut at white.
float4 written(float3 color, float alpha)
{
    return float4(mode.x > 0.5 ? color : saturate(color), alpha);
}

float3 sky_color(float3 direction)
{
    float up = sqrt(saturate(direction.y));
    float down = sqrt(saturate(-direction.y));
    return lerp(lerp(sky_horizon.rgb, sky_top.rgb, up), sky_bottom.rgb, down);
}

// A number from 0 to 1 for each point of a grid, the same on every graphics card.
float cloud_hash(float2 p)
{
    float3 q = frac(float3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return frac((q.x + q.y) * q.z);
}

// Noise that changes smoothly from one point of the grid to the next.
float cloud_noise(float2 p)
{
    float2 i = floor(p);
    float2 f = frac(p);
    float2 s = f * f * (3.0 - 2.0 * f);
    float bottom = lerp(cloud_hash(i), cloud_hash(i + float2(1.0, 0.0)), s.x);
    float top = lerp(cloud_hash(i + float2(0.0, 1.0)), cloud_hash(i + float2(1.0, 1.0)), s.x);
    return lerp(bottom, top, s.y);
}

// Noise in ever finer layers, from 0 to about 1.
float cloud_layers(float2 p)
{
    float sum = 0.0;
    float strength = 0.5;
    for (int i = 0; i < 5; i++) {
        sum += strength * cloud_noise(p);
        p = float2(p.x * 1.7 - p.y * 1.1, p.x * 1.1 + p.y * 1.7) + 17.1;
        strength *= 0.5;
    }
    return sum / 0.97;
}

// The sky `sky` looking along `direction` with the clouds on it; `covered` says how much of it
// they hide there.
float3 clouded_sky(float3 sky, float3 direction, out float covered)
{
    covered = 0.0;
    if (cloud_color.w <= 0.0 || direction.y <= 0.0) {
        return sky;
    }
    // Laid on a flat ceiling, stretched into long banks towards the horizon.
    float2 at = direction.xz / (direction.y + 0.12) / max(cloud_shape.x, 0.1);
    at = float2(at.x * 0.9, at.y * 1.6) + float2(cloud_shape.y, cloud_shape.y * 0.3);
    float cover = cloud_color.w;
    float edge = 0.78 - 0.55 * cover;
    float thick = smoothstep(edge, edge + 0.25, cloud_layers(at));
    covered = thick * smoothstep(0.0, 0.14, direction.y);
    // Warm underneath, where the low sun and the horizon light them, cool where the top of the
    // sky does: warmer low in the sky and towards the sun, darker where thick.
    float2 sunward = -sun_direction.xz * 0.25;
    float shade = smoothstep(edge, edge + 0.4, cloud_layers(at + sunward));
    float towards = saturate(dot(direction, -sun_direction.xyz));
    float low = 1.0 - saturate(direction.y * 2.5);
    float warmth = saturate((1.0 - shade) * (0.3 + 0.7 * low) + pow(towards, 4.0) * 0.5);
    float3 warm = lerp(sky_horizon.rgb, sun_color.rgb, 0.5) * 1.25;
    float3 cool = lerp(sky_top.rgb, float3(1.0, 1.0, 1.0), 0.3) * 0.85;
    float3 lit = cloud_color.rgb * lerp(cool, warm, warmth) +
                 sun_color.rgb * (pow(towards, 6.0) * 0.6 * (1.0 - 0.5 * thick));
    return lerp(sky, lit, covered * 0.92);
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

#ifdef SHADOW_SLOT
Texture2D shadow_map : register(SHADOW_TEXTURE, space2);
SamplerComparisonState shadow_sampler : register(SHADOW_SLOT, space2);

// How much of the sun reaches `world`, on a surface facing `n`: 0 in shadow, 1 in the light. The
// shadow map is read at nine places, each smoothed by the sampler, for a soft edge.
float sun_visibility(float3 world, float3 n)
{
    int cascades = (int)shadow.x;
    float depth = dot(world - eye.xyz, view_forward.xyz);
    if (cascades <= 0 || depth >= shadow.w) {
        return 1.0;
    }
    int cascade = 0;
    for (int i = 0; i < 3; i++) {
        if (i + 1 < cascades && depth > shadow_splits[i]) {
            cascade = i + 1;
        }
    }
    // Looked up a little off the surface, more where the sun grazes it: no speckle on it.
    float slope = 1.0 - saturate(dot(n, -sun_direction.xyz));
    float3 lifted = world + n * (shadow_texels[cascade] * (1.0 + 2.0 * slope));
    float3 at = mul(shadow_matrix[cascade], float4(lifted, 1.0)).xyz;
    if (at.z >= 1.0) {
        return 1.0;
    }
    float lit = 0.0;
    for (int y = -1; y <= 1; y++) {
        for (int x = -1; x <= 1; x++) {
            lit += shadow_map.SampleCmpLevelZero(
                shadow_sampler, at.xy + float2(x, y) * shadow.yz, at.z - 0.0005);
        }
    }
    lit /= 9.0;
    return lerp(lit, 1.0, smoothstep(shadow.w * 0.85, shadow.w, depth));
}
#else
float sun_visibility(float3 world, float3 n)
{
    return 1.0;
}
#endif

static const float pi = 3.14159265;

// The light a surface of colour `albedo`, `metallic` and `roughness` sends towards the eye at
// `world`, where it faces `n`: the sky and the ground around, the sun where nothing shades it, the
// point lights, and a rim along its outline. Diffuse light is in the units of the basic shapes
// (mesh.frag.hlsl): colour times light. Specular light follows GGX (Trowbridge-Reitz),
// Smith-Schlick and Schlick's Fresnel, as glTF's metal-roughness model asks. A thin or leafy
// matter lets `through` of the sun reach what it does not light: leaves, which shade each other,
// glow against the sun instead of turning black.
float3 surface_light(float3 albedo, float metallic, float roughness, float3 n, float3 world,
                     float through)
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
    float seen = 0.0; // how much of the sun reaches it
    if (ndl > 0.0) {
        seen = sun_visibility(world, n);
        float3 h = normalize(l + v);
        float ndh = saturate(dot(n, h));
        float d = ndh * ndh * (a2 - 1.0) + 1.0;
        float distribution = a2 / max(pi * d * d, 0.0001);
        float geometry = (ndl / (ndl * (1.0 - k) + k)) * (ndv / (ndv * (1.0 - k) + k));
        float3 fresnel = f0 + (1.0 - f0) * pow(1.0 - saturate(dot(v, h)), 5.0);
        float3 specular = distribution * geometry * fresnel / max(4.0 * ndl * ndv, 0.0001);
        color += (diffuse * (1.0 - fresnel) + specular * pi) * sun_color.rgb * sun_direction.w * ndl *
                 seen;
    }
    // Still more on the faces turned away from the sun, so that the facets stay told apart.
    color += diffuse * sun_color.rgb * sun_direction.w * through * (1.0 - ndl * seen) *
             (0.6 + 0.4 * abs(dot(n, l)));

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
