-- Roblox Studio: colour the imported parts from the palette. Select the imported model, edit PALETTE, run in the
-- Command Bar. Ctrl+Z undoes it.
-- Keys match the END of each part's name, so "Eye" colours Bear_Eye, and "Bear" (the body) colours the body mesh.
local PALETTE = {
	Bear = "#8d5a3b",
	Eye = "#1b1b1b",
	Teeth = "#f2efe6",
	Tongue = "#d9534f",
	Nose = "#2b2b2b",
	Claws = "#e8e2d0",
}
local MATERIAL = Enum.Material.SmoothPlastic -- or Plastic for the classic look

local ChangeHistoryService = game:GetService("ChangeHistoryService")
local root = game:GetService("Selection"):Get()[1]
assert(root, "Select the imported model in Explorer first")

local recording = ChangeHistoryService:TryBeginRecording("Apply palette")
local done, missing = 0, {}
local used = {}
for _, p in (root:IsA("BasePart") and { root } or root:GetDescendants()) do
	if p:IsA("BasePart") then
		local best, bestLen = nil, 0
		for key, hex in PALETTE do -- the longest matching suffix wins (so "Bear_Eye" beats "Bear")
			if p.Name:sub(-#key) == key and #key > bestLen then best, bestLen = key, #key end
		end
		if best then
			p.Color = Color3.fromHex(PALETTE[best])
			p.Material = MATERIAL
			used[best] = true
			done += 1
		else
			table.insert(missing, p.Name)
		end
	end
end
if recording then ChangeHistoryService:FinishRecording(recording, Enum.FinishRecordingOperation.Commit) end
print(("Coloured %d part(s)."):format(done))
if #missing > 0 then print("No palette entry for: " .. table.concat(missing, ", ")) end
for key in PALETTE do
	if not used[key] then print("Palette entry not used: " .. key) end
end
