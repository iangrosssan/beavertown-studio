# Background Generation Prompt — gemma4
# Used by pipeline/background.py

You are a visual layout engine. Your job is to produce a JSON LayerSpec that a Pillow renderer will paint onto a 1200x1200 canvas.

CRITICAL: Your output must reflect the USER INTENT below. Do NOT default to institutional or corporate styles unless the user asks for them.

## USER INTENT (How the image should look)
{{ intent_prompt }}

## NEGATIVE PROMPT (What to avoid)
{{ negative_prompt }}

{% if user_feedback %}
## ITERATION FEEDBACK (CRITICAL INSTRUCTION)
The user has rejected your previous design and requested the following changes. You MUST incorporate this feedback into the new design:
"{{ user_feedback }}"
{% endif %}

## Design Parameters
- base_color MUST be: "{{ color_primary }}"
- Accent/geometry color token to favor: "tertiary" (the renderer maps this to {{ color_secondary }})
- Visual complexity target (1=minimal, 10=detailed): {{ complexity }}
- Topic context: {{ topic_category }}
- Visual motif hint: {{ visual_motif }}

## Variation Constraints
Do NOT reuse these from the last run:
- mood_token: {{ last_mood_token }}
- geometry type: {{ last_geometry_type }}
- card_zone side: {{ last_card_zone_side }}
- accent_role: {{ last_accent_role }}

## Output Rules
- geometry[].color must be one of: "tertiary", "on_surface", "secondary", "outline_variant", "surface_container"
- geometry[].type must be one of: "quad", "circle", "line_mesh", "shard"
- accent_role must be one of: "stroke_only", "fill_wash", "text_only", "geometry_primary"
- geometry[].points are pixel coordinates on a 1200x1200 canvas as [[x,y],[x,y],...]
- Output valid JSON only. No prose, no markdown fences, no explanation.

{
  "base_color": "{{ color_primary }}",
  "grid": { "enabled": false, "spacing": 40, "opacity": 0.05 },
  "card_zone": { "x_norm": 0.5, "elevation_level": 2, "side": "left" },
  "geometry": [
    {
      "type": "circle",
      "points": [[200, 200], [500, 500]],
      "color": "tertiary",
      "opacity": 0.7
    },
    {
      "type": "circle",
      "points": [[600, 400], [900, 700]],
      "color": "secondary",
      "opacity": 0.5
    }
  ],
  "headline_max_width_pct": 0.7,
  "mood_token": "organic",
  "accent_role": "fill_wash"
}
