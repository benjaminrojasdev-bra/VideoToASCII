#version 330 core

in vec2 TexCoord;
out vec4 FragColor;

uniform sampler2D videoTexture;
uniform sampler2D glyphAtlas;

uniform vec2 gridSize;
uniform float glyphCount;

uniform bool colored;
uniform bool removeWhite;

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
        min(min(color.r, color.g), color.b) > 0.90)
    {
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

    float glyph = floor(
        luminance * (glyphCount - 1.0)
    );

    vec2 atlasUV = vec2(
        (glyph + localUV.x) / glyphCount,
        localUV.y
    );

    float mask = texture(glyphAtlas, atlasUV).r;

    vec3 finalColor = colored
        ? color * mask
        : vec3(mask);

    FragColor = vec4(finalColor, 1.0);
}