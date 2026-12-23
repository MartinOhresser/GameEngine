// The look of the water: the ground seen through it where it is shallow, its own colour where it is
// deep, the sky and the land mirrored in it, the path of the sun, and foam along the shore, on the
// crests and around what stands in it. Written premultiplied: light added, then the share of the
// picture behind it that is hidden.
#define SHADOW_TEXTURE t1
#define SHADOW_SLOT s1
#include "scene.hlsli"
#include "water.hlsli"

Texture2D bottom_map : register(t0, space2);
SamplerState bottom_sampler : register(s0, space2);

static const int most_foams = 48;

cbuffer Water : register(b1, space3)
{
    WaterShape water;
    float4 shallow;  // rgb: the colour of shallow water; w: how far one sees in it
    float4 deepest;  // rgb: the colour of deep water; w: roughness
    float4 land;     // rgb: the colour of the land in the reflections; w: how much of it shows
    float4 detail;   // x: strength of the small waves, y: depth foamed along a shore, z: shapes
    float4 foam_place[most_foams]; // xy: middle (x and z), zw: cosine and sine of the yaw
    float4 foam_size[most_foams];  // xy: half sizes, z: reach, w: strength, below 0 for an ellipse
    float4 foam_ends[most_foams];  // x: share of the width at the front, y: at the back, z: 1 when
                                   // there is no water inside
};

struct Input
{
    float4 clip : SV_Position;
    float3 world : TEXCOORD0;
    float2 rest : TEXCOORD1;
};

float hash_of(float2 cell)
{
    float3 p = frac(float3(cell.xyx) * 0.1031);
    p += dot(p, p.yzx + 33.33);
    return frac((p.x + p.y) * p.z);
}

// Smooth noise from 0 to 1 (x) with its slopes (yz).
float3 noise_slope(float2 at)
{
    float2 cell = floor(at);
    float2 f = at - cell;
    float2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float2 du = 30.0 * f * f * (f * (f - 2.0) + 1.0);
    float a = hash_of(cell);
    float b = hash_of(cell + float2(1.0, 0.0));
    float c = hash_of(cell + float2(0.0, 1.0));
    float d = hash_of(cell + float2(1.0, 1.0));
    float across = a - b - c + d;
    return float3(a + (b - a) * u.x + (c - a) * u.y + across * u.x * u.y,
                  du * (float2(b - a, c - a) + across * u.yx));
}

// The slopes of the small wind waves: layers of noise sliding over one another, each fading where
// it is finer than the pixels.
float2 ripple_slope(float2 at, float seconds, float footprint)
{
    static const float2x2 turned = float2x2(0.8, 0.6, -0.6, 0.8);
    float2 slope = float2(0.0, 0.0);
    float2 place = at * float2(0.55, 0.8);
    float size = 0.7;
    float strength = 0.19;
    for (int i = 0; i < 5; i++) {
        float2 slide = seconds * (0.5 + 0.17 * i) * float2((i & 1) == 0 ? 1.0 : -0.8, 0.45);
        float seen = 1.0 - smoothstep(0.15, 0.6, size * footprint);
        slope += noise_slope(place + slide).yz * strength * seen;
        place = mul(turned, place) * 1.93;
        size *= 1.93;
        strength *= 0.88;
    }
    return slope;
}

// The land mirrored: x: how much of what is seen in the surface it hides, 0 to 1; y: how far. The ray passes near
// the relief or goes into it, with a softer edge the farther it went: small waves blur it.
float2 land_mirrored(float3 from, float3 way)
{
    float found = 0.0;
    float away = 0.0;
    float reach = 1.5;
    int steps = land.w > 0.0 && way.y < 0.75 ? 16 : 0;
    for (int i = 0; i < steps; i++) {
        float3 at = from + way * reach;
        float above = water.surface.x - deep_at(water, bottom_map, bottom_sampler, at.xz) - at.y;
        float soft = 0.3 + 0.06 * reach;
        float hit = smoothstep(-soft, soft, above) * step(0.0, above + at.y - water.surface.x);
        away = found <= 0.0 && hit > 0.0 ? reach : away;
        found = max(found, hit);
        reach *= 1.4;
    }
    return float2(found * land.w, away);
}

// How far `at` is from the outline of a shape in the water, below 0 inside of it.
float beyond_shape(int i, float2 at)
{
    float2 gap = at - foam_place[i].xy;
    float2 turned = float2(gap.x * foam_place[i].z - gap.y * foam_place[i].w,
                           gap.x * foam_place[i].w + gap.y * foam_place[i].z);
    float2 half_size = max(foam_size[i].xy, 0.01);
    if (foam_size[i].w < 0.0) {
        return (length(turned / half_size) - 1.0) * min(half_size.x, half_size.y);
    }
    float along = saturate(abs(turned.y) / half_size.y);
    float end = turned.y < 0.0 ? foam_ends[i].x : foam_ends[i].y;
    half_size.x *= lerp(1.0, end, along * along * along);
    float2 beyond = abs(turned) - half_size;
    return length(max(beyond, 0.0)) + min(max(beyond.x, beyond.y), 0.0);
}

// How near `at` is to the outline of a shape in the water: 1 on it, 0 from its reach on. Below 0
// where a shape keeps the water out.
float around_shapes(float2 at, float ragged)
{
    float most = 0.0;
    bool dry = false;
    int count = min((int)detail.z, most_foams);
    for (int i = 0; i < count; i++) {
        float away = beyond_shape(i, at);
        dry = dry || (away < 0.0 && foam_ends[i].z > 0.5);
        float reach = max(foam_size[i].z, 0.01);
        float near_it = 1.0 - smoothstep(0.15, 1.0, max(away, 0.0) / reach + (ragged - 0.5) * 0.9);
        most = max(most, near_it * abs(foam_size[i].w));
    }
    return dry ? -1.0 : most;
}

// How much of the surface is foam, 0 to 1.
float foam_at(Input input, float column, float deep, float share, float seconds, float footprint)
{
    float2 at = input.world.xz;
    float coarse = noise_slope(at * 0.9 + float2(seconds * 0.12, -seconds * 0.09)).x;
    float fine = noise_slope(at * 3.7 - float2(seconds * 0.21, seconds * 0.16)).x;
    float ragged = coarse * 0.6 + fine * 0.4;
    float foam = around_shapes(at, ragged);
    if (foam < 0.0) {
        discard;
    }
    float width = detail.y;
    if (width > 0.0) {
        // The lip of the water on the sand, then lines that roll in to it.
        foam = max(foam, 1.0 - smoothstep(0.05, 0.6, column / width + (ragged - 0.5) * 1.1));
        float rolling = sin(deep * 4.2 / width + seconds * 1.15 + coarse * 3.0);
        float line_of_foam = smoothstep(0.72, 0.98, rolling) * smoothstep(0.35, 0.7, ragged);
        foam = max(foam, line_of_foam * (1.0 - smoothstep(width, width * 4.5, deep)) * 0.85);
        // The highest crests of a rough sea.
        float height = 0.0;
        for (int i = 0; i < 4; i++) {
            height += water.waves[i].w;
        }
        float crest = (input.world.y - water.surface.x) / max(height, 0.01);
        float rough = smoothstep(0.35, 1.0, height * 2.0);
        foam = max(foam, smoothstep(0.62, 0.95, crest * share) * smoothstep(0.5, 0.8, ragged) * rough);
    }
    // Bubbles: the thinner the foam, the more holes in it, as fine as the pixels let them be.
    float2 drift = at + float2(seconds * 0.05, coarse * 0.4);
    float near_eye = 1.0 - smoothstep(0.03, 0.12, footprint);
    float bubbles = noise_slope(drift * 6.1).x * 0.6 + noise_slope(drift * 14.3).x * 0.4;
    float laced = smoothstep(0.0, 0.3, foam - lerp(0.25, bubbles, near_eye) * 0.85);
    return saturate(foam) * lerp(0.35, 1.0, laced);
}

float4 main(Input input) : SV_Target0
{
    float3 world = input.world;
    float3 to_eye = eye.xyz - world;
    float away = length(to_eye);
    float3 v = to_eye / away;
    // How much of the water a pixel covers, from the angle it is seen by: the derivatives of the
    // place itself would jump from a triangle of the grid to the next.
    float footprint = 0.6 * away * length(fwidth(v)) / max(abs(v.y), 0.04);
    float seconds = water.surface.w;

    float deep = deep_at(water, bottom_map, bottom_sampler, world.xz);
    float column = max(deep + world.y - water.surface.x, 0.0);
    float share = share_at(water, deep);
    float3 n = wave_normal(water, input.rest, share, footprint);
    float2 ripples = ripple_slope(input.rest, seconds, footprint) * detail.x *
                     lerp(0.35, 1.0, saturate(deep / 1.5));
    n = normalize(n + float3(-ripples.x, 0.0, -ripples.y));
    if (v.y < 0.0) {
        n = -n; // seen from under the water
    }
    float ndv = saturate(dot(n, v));

    // Mirrored: the sky, and the land where the ray meets it.
    float glance = 0.02 + 0.98 * pow(1.0 - max(ndv, 0.03), 5.0);
    float3 way = reflect(-v, n);
    // A wave that turns its back mirrors another wave, which mirrors the low sky: never flat.
    way.y = 0.03 + 0.5 * (way.y + sqrt(way.y * way.y + 0.01));
    way = normalize(way);
    float covered;
    float3 clear_sky = sky_color(way);
    float3 clouded = clouded_sky(clear_sky, way, covered);
    // The clouds near the horizon are too fine for the small waves: they would draw rings.
    float3 mirrored = lerp(clear_sky, clouded, 0.7 * smoothstep(0.1, 0.6, way.y));
    float2 shore = land_mirrored(world, way);
    // The side of the land that is seen faces the water: dark against a sun that is behind it.
    float facing = saturate(dot(normalize(float3(-way.x, 0.6, -way.z)), -sun_direction.xyz));
    float3 lit_land = land.rgb * (ambient_sky.rgb * 0.8 + sun_color.rgb * sun_direction.w * facing * 0.5);
    mirrored = lerp(mirrored, fogged(lit_land, world + way * shore.y), shore.x * 0.85);

    // Its own light, and how much of the ground comes through.
    float3 l = -sun_direction.xyz;
    float lit = sun_visibility(world, float3(0.0, 1.0, 0.0));
    float3 daylight = ambient_sky.rgb + sun_color.rgb * sun_direction.w * saturate(l.y + 0.15) * lit;
    float sight = max(shallow.w, 0.01);
    float bend = sqrt(1.0 - (1.0 - v.y * v.y) * 0.5653); // the ray bends down in the water
    float through = exp(-2.3 * column / (max(bend, 0.3) * sight));
    float3 body = lerp(shallow.rgb, deepest.rgb, 1.0 - exp(-column / (sight * 0.9))) * daylight;
    float3 color = body * (1.0 - through) * (1.0 - glance) + mirrored * glance;
    float hidden = 1.0 - through * (1.0 - glance);

    // The path of the sun.
    float ndl = saturate(dot(n, l));
    if (ndl > 0.0) {
        float3 h = normalize(l + v);
        float a = max(deepest.w * deepest.w, 0.002) + min(footprint * 0.004, 0.03);
        float a2 = a * a;
        float ndh = saturate(dot(n, h));
        float d = ndh * ndh * (a2 - 1.0) + 1.0;
        float shine = a2 / max(pi * d * d, 1e-6) * (0.02 + 0.98 * pow(1.0 - saturate(dot(v, h)), 5.0));
        color += min(shine, 40.0) * 0.25 / max(ndv + ndl, 0.1) * sun_color.rgb * sun_direction.w * lit;
    }

    float foam = foam_at(input, column, deep, share, seconds, footprint);
    color = lerp(color, float3(0.86, 0.9, 0.9) * daylight, foam);
    hidden = lerp(hidden, 1.0, foam);

    // In the fog as much as what is behind it.
    float4 seen = written(fogged(color / max(hidden, 0.001), world), hidden);
    return float4(seen.rgb * hidden, hidden);
}
