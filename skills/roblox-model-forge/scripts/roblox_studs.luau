-- Roblox Studio: put Roblox-style studs on every MeshPart/Part of the selected model (works on meshes without UVs).
-- 1) Upload assets/studs_overlay.png (Asset Manager > Import, or the MCP upload tool) and paste its id below.
-- 2) Select your model (or a single part) in Explorer, then run this in the Command Bar. Ctrl+Z undoes it.
local STUDS_ID = "rbxassetid://PASTE_ID_HERE"
local STUD_SIZE = 1.2 -- studs per tile; smaller = more studs
local SKIP = {} -- part names to leave plain, e.g. { Bear_Eye = true }

local ChangeHistoryService = game:GetService("ChangeHistoryService")
local Selection = game:GetService("Selection")

assert(not STUDS_ID:find("PASTE_ID_HERE"), "Paste the uploaded studs_overlay.png asset id into STUDS_ID first")
local root = Selection:Get()[1]
assert(root, "Select the model (or a part) in Explorer first")

local recording = ChangeHistoryService:TryBeginRecording("Add studs")
local count = 0
local targets = root:IsA("BasePart") and { root } or root:GetDescendants()
for _, p in targets do
	if p:IsA("BasePart") and not SKIP[p.Name] then
		for _, d in p:GetChildren() do
			if d:IsA("Texture") and d.Name == "Studs" then d:Destroy() end
		end
		for _, face in Enum.NormalId:GetEnumItems() do
			local t = Instance.new("Texture")
			t.Name, t.Face, t.Texture = "Studs", face, STUDS_ID
			t.StudsPerTileU, t.StudsPerTileV = STUD_SIZE, STUD_SIZE
			t.Parent = p
		end
		count += 1
	end
end
if recording then ChangeHistoryService:FinishRecording(recording, Enum.FinishRecordingOperation.Commit) end
print(("Studs added to %d part(s) of %s"):format(count, root.Name))
