import pcbnew
p='hardware/FC60_RevB.kicad_pcb'
b=pcbnew.LoadBoard(p)
b.BuildConnectivity()
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
print(b.GetFootprints().__len__(),'footprints',len(b.GetTracks()),'segments/vias',len(b.Zones()),'zones')
pcbnew.SaveBoard(p,b)
