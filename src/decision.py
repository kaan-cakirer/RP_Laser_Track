def decide(result_x, result_y, frame_width, frame_height):

    camera_width = frame_width
    camera_height = frame_height

    dead_zone_x = camera_width / 20
    dead_zone_y = camera_height / 20

    center_x = camera_width / 2
    center_y = camera_height / 2

    max_aci_x, min_aci_x = 135, 45
    max_aci_y, min_aci_y = 120, 60
    
    if abs(result_x - center_x) <= dead_zone_x:
        aranan_aci_x = None
    else:
        gelen_x = result_x
        aci_araligi_x = max_aci_x - min_aci_x
        aranan_aci_x = 180 - (min_aci_x + ((gelen_x / camera_width) * aci_araligi_x))
        aranan_aci_x = max(min_aci_x, min(max_aci_x, aranan_aci_x))

    if abs(result_y - center_y) <= dead_zone_y:
        aranan_aci_y = None
    else:
        gelen_y = result_y
        aci_araligi_y = max_aci_y - min_aci_y
        aranan_aci_y = min_aci_y + ((gelen_y / camera_height) * aci_araligi_y)
        aranan_aci_y = max(min_aci_y, min(max_aci_y, aranan_aci_y))

    return aranan_aci_x, aranan_aci_y