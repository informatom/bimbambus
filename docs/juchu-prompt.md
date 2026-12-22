# The prompt for Juchu

The prompt that worked in Google Gemini (Nano Banana) on 2026-12-22, with `mascot2.jpg` and `surri.jpg` attached as style references. It made the first `media/juchu.jpg`; an edit (below) gave it the right current collector.

**Why the first tries failed:** Gemini answered every earlier prompt with "The content did not pass generation review", even a short one without pictures. The words "same artist" made it fear a copy of a real artist's style (the user found this). This prompt asks for "a brand-new, original" character "in the exact illustration style of the attached reference images" instead, and lists the style's features (outlines, shading, eyes, gloves). For the next mascot: describe the style, don't name an artist, not even "the same" one.

```text
Create a brand-new, original 2D cartoon mascot character in the exact illustration style of the attached reference images: thick dark brown outlines, soft shading, big round expressive eyes, and white cartoon gloves. Show only this single new character centered on the canvas.
The Character:
• A small, short, vintage open-air mountain tram car from around 1900 on narrow-gauge wheels.
• Completely open sides with no doors or windows—only slim varnished wooden posts holding up the roof, with wooden cross-benches visible inside.
• A cream-white upper body and an arched cream-white roof with decorative scalloped wooden trim along the roof edge, like an old pavilion.
• A dark green lower chassis, side paneling, and front bumper, featuring one big round brass headlight in the center of the front and a small brass railing on the front platform.
• A small vintage trolley pole current collector on the roof.
• Face & Expression: Big round eyes inside a small front windshield above the headlight, a big white handlebar moustache below, and a proud, cheerful expression.
• Accessories: Wearing a straw boater hat with a navy blue ribbon and a small golden map pin badge.
• Signage: A destination board at the top of the front reading "JUCHU" in playful, bubbly lettering matching the style of the text in the reference images.
Pose & Composition:
• Tilted uphill on a short, steep section of narrow-gauge railway track, climbing happily.
• One white-gloved cartoon hand tips the straw hat in greeting, while the other hand holds a folded paper city map.
• Isolated on a completely flat, solid pure white (#FFFFFF) background with no shadows, no ground plane, and no gradients. Leave a clean white margin around the entire character and track. No text other than "JUCHU".
```

**The edit** (2026-12-22): the first picture had a modern pantograph on the roof (user). This edit, in the same conversation with the picture attached, replaced it and left the rest unchanged:

```text
Keep this exact character, pose, colours and style unchanged. Change only the current collector on the roof: replace the modern pantograph with a single long, thin, old-fashioned trolley pole, mounted at the middle of the roof and angled backwards and upwards, with a small grooved wheel at its tip. Keep the background pure white (#FFFFFF), no shadows, and no text except "JUCHU".
```
