# Anchored item choices and an interactive preview

Use this when an inventory or workbench menu is supposed to open choices beside the part the player clicked. A static image with every selector closed leaves the most important question unanswered.

## Recover the interaction before changing a layout

[DESIGN] Start with the accepted design revision. Open its working prototype at the target viewport if one exists. Record the source tile, alternatives and preview rectangles in the same frame. Capture a top, bottom and side tile, an empty slot, an occupied slot, a blocked child and a page with several alternatives. Pin the data, orientation, zoom and pan for the comparison.

[offline_tested] In an interactive prototype, the alternatives formed a grid next to the selected card. The source and choice squares had different side lengths. A previous implementation resized and shifted the preview whenever a list opened. Record the centre and width of the preview in both states. Compare the gap to the source with the gap between choices. A closed screenshot did not reveal the opening behaviour. <!-- claim: CLAIM-UI-OPEN-STATE-METRICS-130 -->

## Keep the preview still

[DESIGN] Give the popover and the cards a common stage. A child panel that protrudes from its small source card can be clipped. Paint the popover above the cards. Let the real target cover both the card and its right-edge chevron. Decorative glyphs and thumbnails should pass pointer input through. Keep an installed choice and a clear/remove choice separate from the page of actual inventory entities.

[DESIGN] Centre the grid on the source. Open down from the upper arc, up from the lower arc. Flip if the first side lacks room. At a side boundary align the first or last square with the source, then clamp to the usable stage. Include borders, padding, the last partial row and pagination controls in the measurement. Check that stats, confirmation and the original trigger stay reachable. Only the popover changes size or position. Filters can hide cards without changing their model indices.

[source_verified] On DayZ 1.30.164484, the local and screen rectangle methods are distinct. Read the local rectangle of siblings with `GetPos` and `GetSize`. For different parents use `GetScreenPos` and `GetScreenSize` and convert into one space before placement. `SetPos` and `SetSize` affect the widget. `SetModelOrientation` and `SetModelPosition` affect the preview model. See `VANILLA/1_core/proto/enwidgets.c:138-154` and `VANILLA/3_game/gameplay.c:276-283`. <!-- claim: CLAIM-UI-ITEM-RECT-SPACES-130 -->

[source_verified] A real thumbnail is backed by an entity. `ItemPreviewWidget.SetItem` and `SetView` are separate calls. The view index chooses the corresponding bounding points and inventory view. Inspect `VANILLA/3_game/gameplay.c:286-300`. Rebind both when an entity changes and clear stale references when recycling a row. Never derive a 3D guide endpoint from a widget rectangle alone. Verify the registration against rendered landmarks at rest, hide unverified guides while rotating, and verify reset.

## Test the menu the player actually opens

[DESIGN] Trace the action through the menu factory and all derived event handlers. A wrapper that predicts whether Back will close the screen can bypass a correct base handler. Test the public input path with no candidate, a pinned candidate, a pending confirmation and an active drag if supported. The first Back closes the top layer. The next cancels the tentative choice. Only then should Back close the screen. A dedicated close button can still exit directly.

[DESIGN] Compare on hover. Pin a choice on click. Submit exactly one operation at confirmation and correlate it with the authoritative change. If an occupied slot only supports comparison, make the required removal explicit. A child without its support should explain the missing parent. Preserve the entity identity across sorting, pagination and duplicate display names. Revalidate it after a revision change. Test hidden controls, unavailable items, stale replies and a double confirmation. Count actual requests and resulting inventory, including the zero-request paths.

[DESIGN] Check both branches of a stats row. The proposed value, arrow and delta must clear when the row returns to one value. A leftover dash can overlap the last digit even though each comparison value fits. Translate before measuring. [source_verified] `GetTextSize` reports text dimensions. `SetTextExactSize` requires the exact text flag. See `VANILLA/1_core/proto/enwidgets.c:191-194,210`. [DESIGN] Keep full names in the detail view. Hide idle feedback strips explicitly. Check colour and blending separately with a screenshot. <!-- claim: CLAIM-UI-LOCALIZED-WIDTH-130 -->

## Evidence to retain

- [offline_tested] Exercising each edge with a single choice, a full page and a partial page caught a loss of alignment after clamping. The base Back test passed while an animation override still started closing. Testing the final override exposed the failure. <!-- claim: CLAIM-UI-OPEN-STATE-TEST-130 -->
- [runtime_verified] A multiplayer diagnostic session on 1.30.164484 confirmed a sequence of nested attachments and a removal. The preview still moved on opening the list and a placeholder crossed a live value. A passing operation count establishes neither layout fidelity nor the final pixels. <!-- claim: CLAIM-UI-PREVIEW-REGRESSION-130 -->
- [DESIGN] Keep a matched set of native frames for rest, open choices, pending preview, applied, pending removal, restored and closed. Record viewport, package identity, source entity, slot, revision and input route. Distinguish a direct callback, a widget click and the actual player action. Compare the same state on both sides, including the first click after opening, a long translated label and a smaller viewport. Report unobserved states explicitly.

## Isolate a script compile failure

[runtime_verified] DayZDiag 1.30.164484 rejected a call with two inline widget lookups and a compound selection expression. The diagnostic named a conversion from `Class` to `Widget` on the first argument. The same package loaded after extracting the widget arguments to typed locals and assigning the selection test, including an explicit null comparison, to a `bool`. These edits were made together, so the diagnostic does not establish which subexpression caused the failure. <!-- claim: CLAIM-UI-TYPED-WIDGET-ARGS-130 -->

[DESIGN] Reproduce the load with the real script module on both peers. Keep a passing build with the same remaining package entries. Exercise empty, installed, proposed and removal states separately. A translated test can check branching without compiling the original expression.
