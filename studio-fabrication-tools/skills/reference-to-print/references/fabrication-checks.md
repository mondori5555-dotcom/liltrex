# Fabrication decisions

| Check | What qualifies |
|---|---|
| Reference | Show the original shape rule beside the transformed mechanism. If a visual detail contributes nothing, remove it before thinning structural joints. |
| Use | Draw the object in contact with the part it holds. Separate device envelope and connector/hand clearance. For mounts, identify all contact faces and the independent escape/rotation mode. |
| FDM | Choose the strength direction around a real load path. For frequent assembly, avoid narrow parts that rely solely on layer adhesion. Brim and support choices follow the user's constraints and actual layer preview. Do not infer them from geometry alone. |
| Fits | State clearance per side or diametral and which side changes from the current part. Export labeled coupons in the same orientation/material as the real joint, keeping tentative values distinct from measured values. Never call this a physical test unless a physical print was assembled. |
| Motion | Use CAD poses across the travel plus tighter sampling near likely collisions. Check latch engagement in both directions, capture of pins, and moving mass. A rendered GIF is not a clash simulation. |
| Safety | A desktop prototype is not load rated. A metal or rated commercial restraint may be needed around valuable equipment, at height, or where a printed piece could creep or fall. |
| Handoff | Include `README` with assumptions, model parameters, part IDs and assembly order. Include geometry and previews from the same revision; keep source and output original separate. |

Do not copy reference logos or locked source meshes from closed services. Use the reference to extract a principle, not to obscure provenance or license.
