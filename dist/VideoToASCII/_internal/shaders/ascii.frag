#version 330 core

in vec2 TexCoord;
out vec4 FragColor;

uniform sampler2D videoTexture;
uniform sampler2D glyphAtlas;

uniform vec2 gridSize;
uniform float glyphCount;

uniform bool colored;
uniform bool classicRamp;
uniform bool matrixStyle;
uniform bool wordStyle;
uniform bool removeWhite;
uniform bool removeBlack;
uniform float whiteThreshold;
uniform float blackThreshold;

uniform float glowAmount;
uniform float brightness;
uniform float contrast;
uniform float saturation;

void main()
{
    vec2 grid = TexCoord * gridSize;

    vec2 cell = floor(grid);
    vec2 localUV = fract(grid);

    vec2 sampleUV = (cell + 0.5) / gridSize;

    vec3 color = texture(videoTexture, sampleUV).rgb;

    float originalLuminance = dot(
        color,
        vec3(0.299, 0.587, 0.114)
    );

    if (removeWhite &&
        min(min(color.r, color.g), color.b) > whiteThreshold)
    {
        FragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    if (removeBlack && max(max(color.r, color.g), color.b) < blackThreshold) {
        FragColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }

    color = (color - 0.5) * contrast + 0.5;
    color *= brightness;

    color = mix(
        vec3(originalLuminance),
        color,
        saturation
    );

    color = clamp(color, 0.0, 1.0);

    float luminance = dot(
        color,
        vec3(0.299, 0.587, 0.114)
    );

    float level = luminance * (glyphCount - 1.0);
    float glyph = clamp(floor(level + (classicRamp ? 0.0 : 0.5)),
                        0.0, glyphCount - 1.0);

    if (wordStyle) glyph = mod(cell.x, glyphCount);

    vec2 atlasUV = vec2(
        (glyph + localUV.x) / glyphCount,
        localUV.y
    );

    // Avoid linear filtering between adjacent glyphs for the new ramps.
    if (!classicRamp) {
        vec2 halfTexel = 0.5 / vec2(textureSize(glyphAtlas, 0));
        atlasUV.x = clamp(atlasUV.x, glyph / glyphCount + halfTexel.x,
                          (glyph + 1.0) / glyphCount - halfTexel.x);
        atlasUV.y = clamp(atlasUV.y, halfTexel.y, 1.0 - halfTexel.y);
    }
    float mask = texture(glyphAtlas, atlasUV).r;

    if (glowAmount > 0.0) {
        vec2 pixel = 1.0 / vec2(textureSize(glyphAtlas, 0));
        vec2 lower = vec2(glyph / glyphCount + pixel.x * 0.5, pixel.y * 0.5);
        vec2 upper = vec2((glyph + 1.0) / glyphCount - pixel.x * 0.5, 1.0 - pixel.y * 0.5);
        vec2 d = pixel * 2.0;
        float halo = (texture(glyphAtlas, clamp(atlasUV + vec2(d.x, 0), lower, upper)).r +
                      texture(glyphAtlas, clamp(atlasUV - vec2(d.x, 0), lower, upper)).r +
                      texture(glyphAtlas, clamp(atlasUV + vec2(0, d.y), lower, upper)).r +
                      texture(glyphAtlas, clamp(atlasUV - vec2(0, d.y), lower, upper)).r) * 0.25;
        mask = clamp(mask + halo * glowAmount, 0.0, 1.0);
    }
    if (wordStyle && !colored) mask *= luminance;

    vec3 finalColor = colored
        ? color * mask
        : (matrixStyle ? vec3(38.0, 255.0, 89.0) / 255.0 * mask : vec3(mask));

    FragColor = vec4(finalColor, 1.0);
}