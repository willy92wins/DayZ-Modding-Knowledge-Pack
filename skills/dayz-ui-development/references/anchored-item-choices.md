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

## Readable choices in a small tile

[DESIGN] Give the slot, the item and the state different jobs. The slot tells the player what fits. Each open choice identifies a particular model or an explicit empty option. The selected tile and the proposed change must remain distinguishable after a pointer leaves the grid. Keep the full localized name in the details and confirmation, including the parent when two mounts expose similar sockets.

[offline_tested] Two parts can have distinct full names and still become indistinguishable as short labels. Group choices by each slot the item can actually occupy, including alternate slots. Trim and normalize labels, compare case-insensitively and report both class names on collision. A short label should survive the width budget without an ellipsis. Rejecting a duplicate within an unrelated slot would hide a valid reuse. <!-- claim: CLAIM-UI-ITEM-SHORT-LABELS-130 -->

[DESIGN] Reserve the chevron, status glyph, padding and a small rounding margin before measuring the title. Measure labels together with any pending-change prefix. Use the actual localized text, font, rendered size and fallback glyphs. An advance table from the local font can screen the whole catalogue offline. Check the marginal cases in the engine after the widget has its actual dimensions. Keep the font files and extracted glyph data out of distributed examples.

## Keep a guide on the visible part

[source_verified] The preview exposes its item, orientation, position and view index. An entity supplies local memory points and transforms between model and world space. Read the visible entity on every change of preview. A clone can carry a different tree from the object the server owns. <!-- claim: CLAIM-UI-ITEM-LIVE-TRANSFORMS-130 -->

[runtime_verified] In a multiplayer diagnostic capture, some child entities returned local coordinates with both horizontal axes reversed relative to the authoring mesh. The named endpoints changed sign along with the basis. Applying the authoring coordinates directly displaced a surface witness. Expressing the witness as a fraction between the two corresponding named points, rebuilding it from the live pair and transforming through the displayed root removed that reversal in the measured views. <!-- claim: CLAIM-UI-ITEM-AXIS-PAIR-130 -->

[DESIGN] For each non-degenerate axis, take the signed difference between the two named endpoints in the source model, then divide the offset of the witness from the first endpoint by that difference. Rebuild the live point from the same first endpoint and signed span. Preserve the correspondence even if a point named minimum has the larger coordinate. Sorting is appropriate later, when forming an envelope. Reject missing points, a near-zero span, an unexpected change of basis or a different model revision. An arbitrary rotation requires a full verified transform.

[DESIGN] To frame an assembly, transform all eight corners of each child's active bounds into root space before combining bounds. Check the root's view hint independently of the combined centre. Record the full screen rectangle of the preview, including its parents' offsets. Test camera orbit and model rotation as separate hypotheses. A visually plausible silhouette can still project anchors onto the wrong pieces. Use a held-out host, a nested child, and both a proposed and an installed configuration. Mask any overlapping controls. Score the outline in both directions and test each visible point against the front surface of its own mesh.

[DESIGN] Collect a fresh reference image before arming time-sensitive captures. Pair each subsequent frame with the client timestamps for entry and exit, the same session and the corresponding server revision. A late frame with the correct-looking model is inconclusive. Keep raw interaction, rendering and shutdown results separate. Preserve every diagnostic from the original run.

## Separate layout, draw order and input

[runtime_verified] An attached magazine appeared in a preview even though the camera behaved as if its bounding box were absent. Keeping the mesh and omitting only that box predicted the outline of the assembled control. The original widget clipped the magazine. Increasing the height around the same centre preserved scale on this width-limited example. Check other model families and aspect ratios separately. <!-- claim: CLAIM-UI-ITEM-MAG-FRAMING-130 -->

[DESIGN] Run a four-way comparison before adjusting the model. Compare a bare host, a fitted part, a magazine and the complete assembly. Render every visible mesh in the reference calculation, including fixed visual proxies without inventory entities. Vary only the set of boxes used for framing. Keep first and last views independent. Record margin to each edge and test the opaque pixels of the new silhouette against all occupied screen regions.

[runtime_verified] In a diagnostic layout the same canvas strokes passed behind the preview at sort values 0, 1 and 15. They passed in front at 100. Raising the whole layout to 950 in a second test hid the preview while leaving its surrounding widgets visible. Restoring the root order recovered the image. These numbers describe the tested hierarchy. <!-- claim: CLAIM-UI-PREVIEW-DRAW-ORDER-130 -->

[DESIGN] Test the layer in the same parent as the preview. Draw a diagnostic stroke across both a solid part of the object and an empty reference patch. Check the colour on both sides. Paint labels over the guide, keep cards and the open grid above both, and make decorative overlays ignore pointer input. Remove the diagnostic strokes before delivery. Replay clicks through occupied and transparent portions of each layer.

[runtime_verified] A 13-pixel font request produced text measuring 19 pixels high on a tested layout. A label area based only on the requested font size clipped the text. Recheck the rendered height after assigning text and settling the layout. Leave room for the outline and move a top label clear of its own endpoint. <!-- claim: CLAIM-UI-PREVIEW-MEASURED-HEIGHT-130 -->

[DESIGN] A preview can overlap a button's rectangle even when there is no overlap with the visible mesh. Check both rectangles for input and the actual silhouette for visibility. During a selection the open grid can cover a different slot's guide. Preserve the source square, its chevron and the action controls, then verify the closed state again. At each screen height, test opening above, below, near both sides, with the stats panel folded and with a pending edit.

## Distinguish a camera error from a model error

[runtime_verified] A dedicated server reported a zero displacement for some fitted children while the client resolved the expected socket offsets. A preview image, its client-side transform and the matching compiled model agreed on the displaced position. A successful inventory operation alone gave no evidence of the rendered placement. <!-- claim: CLAIM-UI-CHILD-POSE-PEERS-130 -->

[DESIGN] Capture a client transform and identify the same equipped object and parent on the server. Compare both against the exact compiled proxy and the source. Save the difference by axis. Use the observed client pose for image checks and retain a separate finding for any server discrepancy. Avoid treating the two readings as interchangeable.

## Check the pose before tuning the camera

[runtime_verified] An assembly in a preview could show a fixed mesh without a separate inventory entity. A different preview showed fitted accessories while the root and the magazine were missing. The second image was incomplete even though the expected items were present in the inventory tree. <!-- claim: CLAIM-UI-PREVIEW-STATIC-BRANCH-130 -->

[DESIGN] Resolve each drawn surface from the deployed model. Check root geometry, registered child slots, static proxies and ordinary inventory children separately. Project each candidate with a depth test. Count its pixels outside all other meshes and outside UI decoration. An empty exclusive area gives no visual evidence either way. Check again with the item removed or the viewpoint changed. If two meshes share a surface, compare triangle corners, winding, material and UVs before classifying a duplicate.

[DESIGN] When the first image is incomplete, record the widget size and pose alongside the object identity and inventory tree. Test a fresh item, the same binding after a wait, a direct refresh, a clear followed by a rebind, switching to a known control and back, and a new instance. Record the first bad frame as well as later ones. Keep capture validity separate from visual correctness. Discard frames from other windows or other sessions.

[runtime_verified] Reading vertex positions from a live diagnostic model caused an access violation in a controlled client probe. Successful compilation and a nonzero vertex count did not establish that the call was safe for that geometry. <!-- claim: CLAIM-UI-LOD-PROBE-BOUNDARY-130 -->

[DESIGN] Read triangle data offline from the exact authored and compiled models. In the client record supported attachment and memory-point transforms. Compare them with both models in the same frame and retain any discrepancy. Avoid adding experimental mesh readback to a menu, a scheduled update or a multiplayer session.

## Name the actual parent in the details panel

[source_verified] The current inventory location supplies the parent, item, location type and physical slot. To confirm a mounted part, look up the occupant of that slot on that parent. Read the actual location again after the inventory has settled. <!-- claim: CLAIM-UI-ITEM-PARENT-LOCATION-130 -->

[offline_tested] Replaying client inventory trees exposed misleading support labels. A dependency list sometimes named the first possible support when another item carried the part. It could also name a support for an object attached directly to the root. Matching the concrete parent, slot and occupant resolved both cases in the replay. <!-- claim: CLAIM-UI-ITEM-PARENT-IDENTITY-130 -->

[DESIGN] Distinguish three questions. Where does this installed object live? Where would this proposed item go? What is missing from this empty slot? Read a current location for the first question and the same resolver used for the real operation for the second. For the third, identify the first missing bridge to a legal target. A handguard might already be mounted while a short rail section on it is still missing. Suppress stale text during a transfer. Test direct and nested children, two identical mounts, missing supports, a pending replacement and a moved item.

## Calibrate a preview with a held-out assembly

[offline_tested] A measured set of unrotated previews fit a perspective model with a focal length of half the screen height divided by the tangent of ten degrees. Projecting the corners of the active bounds and fitting the limiting dimension to about 92 percent of the widget predicted the reference outline. An attachment could alter the centre and distance together. These values are starting hypotheses for reproducing that camera. Validate them again on a different profile, screen height, view and game version. <!-- claim: CLAIM-UI-PREVIEW-CALIBRATION-130 -->

[DESIGN] Take right, up and forward unit vectors from the verified camera basis. For a point relative to the assembled centre, compute depth as the camera distance minus the component pointing toward the camera. Reject invalid or nonpositive depths. Scale each transverse component by focal length divided by depth, then apply the measured screen signs and widget centre. Estimate distance from the dominant dimension, project all corners, and refine until each projected edge stays within its budget. Measure error on a second item before using the result to draw a guide. Recheck when changing the preview index, orbit, attachments or zoom.

## Measure the effect of a preview offset

[source_verified] In `VANILLA/3_game/gameplay.c:276-301`, `ItemPreviewWidget` inherits `SetModelPosition(vector)` and `GetModelPosition()` from `PreviewWidget`. The declarations give no conversion between a vector component and screen pixels. <!-- claim: CLAIM-UI-ITEM-VECTOR-CONTRACT-130 -->

[runtime_verified] In a fixed client preview, small positive X and Y offsets read back correctly but produced no measurable translation of the silhouette. A positive Z offset reduced the silhouette. A negative one cut off the right edge. Changing the widget size also changed the image. These observations cover the tested object, pose and widget. <!-- claim: CLAIM-UI-ITEM-OFFSET-READBACK-130 -->

[DESIGN] Bind the item, let the view settle and record the screen rectangle, orientation, reported offset, root and mounted children before and after each frame. Move one component at a time. Include a reset, a second rectangle with the same aspect ratio and a second assembly. Tie each image to the event that actually changed the displayed item.

[offline_tested] For one complete silhouette, a scale law fitted from a positive Z offset predicted the measured scale at a second positive offset within 0.001. A second assembly with missing geometry produced a different estimate. That estimate cannot validate transfer across intact items. A clipped reference did not provide the full dimensions needed for this estimate. <!-- claim: CLAIM-UI-ITEM-HOLDOUT-SCALE-130 -->

[DESIGN] With a complete reference at zero and a measured scale ratio s at a positive offset z, a candidate coefficient is k = (1/s - 1)/z. Predict another offset using s = 1/(1 + k z). Keep the prediction before measuring the held-out frame. Compare both axes, the fitted centre and the error along the outline. If zero is cropped, fit the reciprocal of an absolute width or height using two complete frames and reserve a third to check the fit.

[DESIGN] Record clearance at each edge of the inner viewport. Allow for residual error, text overlays and the difference between the widget and the actual clip region. Keep screen-space panning separate. Recheck guide endpoints and hit targets at the new size. A cropped reference, invisible receiver or changed pose leaves the framing estimate unresolved.

## Skip geometry reads on items without a model

[source_verified] `GetLODByName` in `VANILLA/3_game/entities/object.c:106-118` enumerates levels before comparing names. A null result check in the caller runs after that enumeration. <!-- claim: CLAIM-UI-ITEM-LOD-ORDER-130 -->

[runtime_verified] A client diagnostic ended in an access violation while attempting a level lookup for an inventory item without a separate mesh. The host already displayed that part. The last call site identifies the failing probe. It does not establish a general engine rule about every item without a model. <!-- claim: CLAIM-UI-ITEM-ABSENT-MODEL-130 -->

[DESIGN] Inspect the effective model property in the right configuration branch, including inheritance. Keep logical children in the inventory trace even when they have no standalone geometry. Skip level and vertex probes for those children. Measure the host separately and report unavailable geometric evidence explicitly.

## Refresh a calculated row when its inputs change

[runtime_verified] In a dedicated server test, changing the ammunition in the same item changed the weight returned by the menu's data source. The assembly revision stayed the same. Repainting on a remote client was outside that test. <!-- claim: CLAIM-UI-CONTENTS-INVALIDATION-130 -->

[DESIGN] Track the inputs that determine the displayed value. For a loading operation, include both weight and permission to edit. These can change independently. Invalidate the affected calculation when either changes. Keep this refresh separate from the server acknowledgement of a pending operation. Recheck the permission before accepting an edit.

[DESIGN] For a client check, leave the panel open and vary the contents of the same item. Compare the dry and current values, the availability of dependent rows and the enabled state of the controls. Record the server revision and the pending request before and after each change. Include an unknown value followed by recovery, and a transition to a state that forbids editing.

## Prove that a capture belongs to the displayed state

[runtime_verified] A capture service returned `null` for `frame_stale` on its first image, when no previous frame was available for comparison. In a separate run with an unscored reference capture, the scored images returned `false`. Another trial stopped at an all-black reference before the action. <!-- claim: CLAIM-UI-FRAME-REFERENCE-130 -->

[DESIGN] Take an unscored reference before triggering the action. Validate the target client, resolution and visible state. If freshness is unknown, collect another observation within the same stable state or mark the sample inconclusive. Keep the raw response. Never substitute a later frame for a time-sensitive sample after the event.

[DESIGN] To investigate a grey preview, compare the same item in the same scene twice, first on a reused widget and then on a fresh one. Include an item that renders in colour and a colour reference outside the preview. Compare equal delays from assignment. A grey silhouette alone cannot distinguish a texture problem from a lighting, streaming or capture problem.

## Keep comparison separate from removal

[offline_tested] In an event replay, a player selected a replacement for an occupied slot while comparing parts. Pressing the action button twice sent a removal request to the test double. Requiring an explicit empty choice before confirmation prevented that request. The test exercised the menu handlers with injected events. It did not measure physical input, rendering or network delivery. <!-- claim: CLAIM-UI-COMPARISON-REMOVE-131 -->

[DESIGN] Track the installed object, the proposed replacement, the explicit choice to empty a slot and any request in progress separately. When the user hides a proposal with a filter, disable its action or clear the proposal. Opening a slot, hovering and comparing should leave the installed object alone. Name the action after the change the player is about to confirm.

[DESIGN] Record requests as well as visible state. Start with an occupied slot. Compare another item, press the action twice, then change the filter and try again. Expect zero removal requests. Select the empty choice, cancel, and check that the original item remains. Next, confirm removal once and press the button again before the reply. Expect a single request. Repeat with the secondary mouse button and with editing disabled.

[DESIGN] Check both mouse-down and click on the real widget tree. If both fire for one gesture, verify that they agree on the button and that only one handler commits the change. Use a separate in-game check for focus, propagation through child widgets and the reply from the server.

## Measure an opaque preview on two backgrounds

[runtime_verified] We captured an object on dark and light panels with the same pose, screen rectangle and contents in each pair. Empty frames confirmed that the panels were clear. We repeated two of the four views at the end. In a separate comparison, a translucent cover revealed the same internal detail when the item was empty and full. <!-- claim: CLAIM-UI-OPAQUE-PANELS-132 -->

[offline_tested] We classified a pixel as opaque when the largest absolute difference between corresponding RGB channels on the two backgrounds was below 18 on an 8-bit scale. Comparing the original and revised covers across four angles and two fill states gave a silhouette intersection over union above 0.9999 in all eight pairs. The repeated views showed no changes of 18 or more in the opaque region. This threshold describes one experiment. <!-- claim: CLAIM-UI-OPAQUE-PIXELS-132 -->

[DESIGN] Lock the pose and camera, verify a clear margin around each cell and compare corresponding screen pixels. Check that empty panels differ strongly across the entire measured area. Hide overlays and verify the lower strip. Repeat with stricter and looser thresholds. A nearly transparent surface can follow the background and disappear from this mask. Keep a separate view of its edges and material.

[DESIGN] To compare shading, alternate original, proposed and original in one cell. Include an unchanged copy and reverse the order. Treat position, orientation and automatic exposure as potential sources of variation.

## Predict a new frame before drawing the guides

[DESIGN] Compute each span of the projected bounds relative to its matching widget dimension. The larger ratio identifies the limiting axis in this estimate. For a tall attachment cropped at the top, check whether a taller rectangle leaves room for it while retaining the same horizontal scale. Recheck the axis, centre and visible outline after changing the rectangle. Preserve the measured behaviour of each assembly when deciding which children influence the fit.

[DESIGN] Test this estimate at 1920 × 1080 with the model in metres. Call the widget width and height in screen pixels w and h. Project the active bounding box onto the camera right and up axes before applying perspective. Divide the resulting spans by w and h respectively. Estimate the initial distance as the larger ratio times the focal length in pixels divided by 0.92. For a positive model offset z, add z × 1920 / w if width limits the fit or z × 1080 / h if height limits it. Project the mesh with perspective at the estimated distance. Keep the centre and axes fixed while varying z. Check which children the fit includes by testing the same preview with those children attached and removed.

[offline_tested] In twelve client views with positive offsets, this estimate gave an intersection over union of at least 0.92. The 90th percentile of edge distance in both directions combined was at most three pixels. A second estimate that rounded the multiplier down to tenths also passed the outline check in eleven views. These measurements leave the exact conversion unresolved. Other assemblies, poses and resolutions need separate checks. <!-- claim: CLAIM-UI-OFFSET-OUTLINE-132 -->

[DESIGN] Compare the predicted silhouette with a held-out frame before reusing guide positions. Measure overlap, edge error and clearance to each card separately. Count clear pixels between the object and the nearest card. Include empty slots and both directions of the expanded list. Only enable a guide after confirming the item, parent, socket, camera basis, screen resolution and the visible surface at its endpoint. Retain the framing measurement if a hidden endpoint fails its own check.

## Give the diagnostic camera a clear lifetime

[runtime_verified] The client reported two access violations while testing a held object. In the second run, the last logged call was a query for the current camera after the test camera had been deactivated. We removed that query while the test camera was inactive. Two subsequent sessions completed four observations each. A separate session stopped when a screenshot failed and the client shut down normally. These results leave the engine's internal cause open. <!-- claim: CLAIM-UI-CAMERA-AFTER-SWITCH-133 -->

[DESIGN] Track the camera you created. Record its state immediately before switching views. After deactivation wait until the game has established the next active camera and you have confirmed which view it belongs to before reading axes or field of view. If that confirmation never arrives, end the observation at the last known state. Log the call site and the preceding state on separate lines so a failed lookup cannot erase the last observation.

## Confirm the frame belongs to the action

[DESIGN] Before measuring the first action, obtain a reference and check that a later frame is fresh. Keep both out of the results. Tie each measured screenshot to a unique session, an action number and matching client and server observations. A short visible marker outside the measured area helps detect an earlier frame. Retain the original picture. If the marker, fresh frame status or item identity is missing, leave the observation open. Check the final view only after both sides have confirmed it.

## Check the picture inside each tile

[runtime_verified] The client reported visible item previews in a row of tiles, but none of the eight expected pictures appeared. Hiding the backgrounds left all eight blank. Changing the sort order of the preview widgets brought back seven. Changing only their parent frames in a separate trial brought back all eight. One combination also hid every coloured guide point. The widget tree listed the same visible labels in both states. <!-- claim: CLAIM-UI-PREVIEW-DRAW-ORDER-133 -->

[runtime_verified] In a follow-up test, three of five layer arrangements showed all eight icons, seven guide lines, eight points and seven labels. One used sort 100 for the lines, 101 for labels, 110 for cards, 111 for card previews, 120 for the popover and 121 for its previews. The choice frames stayed at zero. Two test lines drawn across the cards stopped at their borders. Another arrangement showed the icons but left the test lines on top. Restoring the original sort values brought back the original picture without restoring the order of every sibling. <!-- claim: CLAIM-UI-CHECK-POPOVER-OCCLUSION-133 -->

[DESIGN] Treat these values as an example for this widget tree. Check the actual order and overlap again when a parent changes. Start from a fixed scene. Save the sort values of the slot, the popover, each choice and its ItemPreviewWidget. Change one level at a time. Compare the same tile with a known empty tile and with a picture of that item in the same position. Look for an icon, its neighbour, guide points and readable labels in the original pixels. Test a line that crosses a card and another that stays clear. Check both the closed and expanded selector. A call to SetSort can change sibling order. Verify the result in a fresh session with the final layout.

## Measure the available label space

[runtime_verified] A translated label measured 145 by 19 pixels on a 1920 by 1080 client. The widget was 148 by 24 pixels and the layout reserved five horizontal pixels. The available width fell two pixels short. The point was visible but the text was missing. <!-- claim: CLAIM-UI-MEASURE-LABEL-133 -->

[DESIGN] Measure the rendered text with GetTextSize and the widget with GetScreenSize at the current scale. Apply the margin in the same units. If a single label needs a wider box, check the nearest screen edge, the next label and the open selector before changing other slots. Retest the longest translations at the smallest supported resolution. A failed label should leave its point and unrelated labels intact.

## Verify the item name beside the fire mode

[runtime_verified] In client HUD tests a long name extended into the firing mode. A second name reached the neighbouring text area. The layout reported a zero alpha on a parent during one sample. The corresponding capture still showed text. After the HUD used short labels, both names were readable in full at the tested size. The width of a third, unchanged label was the same in both runs. <!-- claim: CLAIM-UI-HUD-NEIGHBOURS-133 -->

[DESIGN] Measure the right edge of the rendered name against the left edge of the closest occupied neighbour. Take both positions in screen pixels after the HUD update. Log the full string and the displayed string separately. A difference can be intentional. Check the original screenshot at native size for the final character, the firing mode and the range. Keep a short control label to catch accidental changes of font or scale.

## Keep the evidence tied to the image

[offline_tested] A log filter removed long strings of digits from a diagnostic sequence, including binary patterns used to identify individual pictures. The filtered records alone could no longer establish which picture belonged to which action. <!-- claim: CLAIM-UI-PICTURE-LOG-FILTER-133 -->

[DESIGN] Use a short, nonpersonal identifier per capture. Test it through the same export and privacy filters used for reviews. Match the displayed mark, the corresponding log entry and the saved image before accepting a result. If the identifier is missing, keep the result unresolved. Preserve the filters and keep source logs private.
