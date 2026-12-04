import base64
import json
import struct

# Codes de probabilité découverts aux offsets 0x02 et 0x03
DROP_PROBABILITIES = {
    0: {"percent": 100.0, "fraction": "1/1"},
    1: {"percent": 12.5, "fraction": "1/8"},
    2: {"percent": 6.25, "fraction": "1/16"},
    3: {"percent": 3.125, "fraction": "1/32"},
    4: {"percent": 1.5625, "fraction": "1/64"},
    5: {"percent": 0.78125, "fraction": "1/128"},
    6: {"percent": 0.390625, "fraction": "1/256"},
    7: {"percent": 0.0, "fraction": "no drop"},
}

def load_binary_data(file_path):
    """load a row binary file, hexadecimal or base64."""
    with open(file_path, "rb") as f:
        raw = f.read()

    try:
        text = raw.decode("utf-8").strip()
        clean_hex = "".join(text.split())

        if ( clean_hex and all(c in "0123456789abcdefABCDEF" for c in clean_hex) and len(clean_hex) % 2 == 0 ):
            return bytes.fromhex(clean_hex)
        else :
            return base64.b64decode(text, validate=True)

    except (UnicodeDecodeError, ValueError):
        return raw


def decode_drop_probability(code):
    """convert a drop code into a readable probability."""
    result = DROP_PROBABILITIES.get(code)

    if result is None:
        return None
    else:
        return result["fraction"]


def parse_dq9_nat_to_json(input_path, output_json_name):

    data = load_binary_data(input_path)

    header_size = 4
    record_size = 132  # 0x84 octets

    if len(data) < header_size:
        raise ValueError("file too short or invalid.")

    header_count = struct.unpack_from("<I", data, 0)[0]

    available_bytes = len(data) - header_size
    actual_records = available_bytes // record_size
    remaining_bytes = available_bytes % record_size

    if header_count != actual_records:
        print(
            f"Warning : header ={header_count}, "
            f"recording found at ={actual_records}"
        )

    if remaining_bytes:
        print(
            f"Warning : {remaining_bytes} bytes "
            "left after recordings."
        )

    monsters = []

    for i in range(actual_records):

        offset = header_size + (i * record_size)
        chunk = data[offset:offset + record_size]
        
        # -------------------------------------------------
        # 0x00 - 0x01 : 0x8000 | monster_id (u16 LE)
        # -------------------------------------------------
        monster_id_raw = struct.unpack_from("<H", chunk, 0x00)[0]
        monster_intern_id = monster_id_raw & 0x7FFF
        
        # -------------------------------------------------
        # 0x02 - 0x03 : drop probability id
        # -------------------------------------------------
        common_drop_rate = chunk[0x02]
        common_drop_probability = decode_drop_probability(common_drop_rate)
        rare_drop_rate = chunk[0x03]
        rare_drop_probability = decode_drop_probability(rare_drop_rate)

       # -------------------------------------------------
        # 0x04 - 0x07 : item drop id
        # -------------------------------------------------
        id_common_drop = struct.unpack_from("<H", chunk, 0x04)[0]
        id_rare_drop = struct.unpack_from("<H", chunk, 0x06)[0]

        # -------------------------------------------------
        # 0x08 - 0x0B : exp
        #               max exp value = 240 000 = 0x03 A9 80
        # -------------------------------------------------
        exp = struct.unpack_from("<2H", chunk, 0x08)[0]

        # -------------------------------------------------
        # 0x0C - 0x0D : gold
        #               max gold value = 10 080 = 0x27 60
        # -------------------------------------------------
        gold = struct.unpack_from("<H", chunk, 0x0C)[0]
        
        # -------------------------------------------------
        # 0x0E - 0x2B : unknown field = 0x1D = 29 octet
        # -------------------------------------------------
        unknown_0x0e_0x2b = chunk[0x0E:0x2C].hex(" ")

        # -------------------------------------------------
        # 0x2C - 0x5B : unknown field, bytes appears always equals 0x00
        # -------------------------------------------------
        reserved_0x2c_0x5b = chunk[0x2C:0x5C].hex(" ")

        # -------------------------------------------------
        # 0x5C - 0x65 : base statistic
        # -------------------------------------------------
        hp, mp, atk, defense, agi = struct.unpack_from("<5H", chunk, 0x5C)

        # -------------------------------------------------
        # 0x66 - 0x6B : des 0 de padding  --> à vérifier
        # -------------------------------------------------
        padding_between_baseStat_and_resist = struct.unpack_from("<3H", chunk, 0x66)

        # -------------------------------------------------
        # 0x6C - 0x72 : elemental resistance #TODO check the order of elemental resistances
        # -------------------------------------------------
        fire, ice, wind, blast, earth, dark, light = list(chunk[0x6C:0x73])
        #feu = struct.unpack_from("<B", chunk, 0x6C)
        #glace = struct.unpack_from("<B", chunk, 0x6D)
        #vent = struct.unpack_from("<B", chunk, 0x6E)
        #explosion = struct.unpack_from("<B", chunk, 0x6F)
        #terre = struct.unpack_from("<B", chunk, 0x70)
        #tenebres = struct.unpack_from("<B", chunk, 0x71)
        #lumiere = struct.unpack_from("<B", chunk, 0x72)

        # -------------------------------------------------
        # 0x6C - 0x72 : alignement ? valeur = 100 #TODO check what this data is
        # -------------------------------------------------
        unknow_0x73 = chunk[0x73]

        # -------------------------------------------------
        # 0x74 - 0x81 : resistance status et altération  #TODO check the order of resistances
        # -------------------------------------------------
        #TODO: trouver le vrai ordre des résistances. voir si le champ précédent n'est pas confondu avec un résistance
        (res_unknown1, res_unknown2, res_unknown3, res_unknown4, res_unknown5, res_unknown6, res_unknown7, res_unknown8, 
         res_unknown9, res_unknown10, res_unknown11, res_unknown12, res_unknown13, res_unknown14, ) = list(chunk[0x74:0x82])
        #name in french of those resistances
        #illusion, sommeil, mort, drainPM, confusion, stop_PerteDeTour, silence, poison, paralysie, baisseAtk, 
        #baisseDef, baisseVit, baisseResMagic, charme 

        # -------------------------------------------------
        # 0x6C - 0x83 : padding, valeur = 00 00
        # -------------------------------------------------
        padding_end = struct.unpack_from("<H", chunk, 0x82)
        
        # -------------------------------------------------
        # Fiche complète en json
        # -------------------------------------------------
        monsters.append({
            "monstre_id_intern": monster_intern_id,
            
            "stats": {
                "hp": hp,
                "mp": mp,
                "atk": atk,
                "def": defense,
                "agi": agi,
                "exp": exp,
                "gold": gold,
            },

            "drops": {
                "id_item_common": id_common_drop,
                "code_item_common": common_drop_rate,
                "proba_item_common": common_drop_probability,
                "id_item_rare": id_rare_drop,
                "code_item_rare": rare_drop_rate,
                "proba_item_rare": rare_drop_probability,
            },

            "resistances_elementaire": {
                "fire": fire,
                "ice": ice,
                "wind": wind,
                "blast": blast,
                "earth": earth,
                "dark": dark,
                "light": light, 
            },
            
            #"resistances_status_et_alteration": { "Illusion": illusion, "Sommeil": sommeil, "Mort": mort,  "DrainPM": drainPM,  "Confusion": confusion, "Stop_PerteDeTour": stop_PerteDeTour,  "Silence": silence, "Poison": poison,  "Paralysie": paralysie, "BaisseAtk": baisseAtk, "BaisseDef": baisseDef,  "BaisseVit": baisseVit,  "BaisseResMagic": baisseResMagic, "Charme": charme, },
            
            "resistances_status_et_alteration": {
                "res01":res_unknown1, 
                "res02":res_unknown2, 
                "res03":res_unknown3, 
                "res04":res_unknown4, 
                "res05":res_unknown5, 
                "res06":res_unknown6, 
                "res07":res_unknown7, 
                "res08":res_unknown8, 
                "res09":res_unknown9, 
                "res10":res_unknown10, 
                "res11":res_unknown11, 
                "res12":res_unknown12, 
                "res13":res_unknown13, 
                "res14":res_unknown14
            },
            
            "to_investigate": {
                "unknown_0x0e_0x5b": unknown_0x0e_0x2b,
                "alignement_dans_resistances": unknow_0x73, #unknow_0x73 = 100 pour tout les monstres
                "monster_data_bytes": chunk.hex(" "), #usefull to check the binary to make hypothesis
            },

            "padding": {
                "padding_between_baseStat_and_resistances": padding_between_baseStat_and_resist, #00 00 00 for all monstre data
                "padding_fin": padding_end, #00 00 00 for all monstre data
            },
        })

    output_data = {
        "game": "Dragon Quest IX: Les Sentinelles du firmament (EU)",
        "header_count": header_count,
        "total_extracted": len(monsters),
        "record_size": record_size,
        "monsters": monsters,
    }

    with open(output_json_name, "w", encoding="utf-8") as f:
        json.dump(
            output_data,
            f,
            indent=2,
            ensure_ascii=False
        )

    print(
        f"Export JSON réussi : {len(monsters)} monstres "
        f"enregistrés dans {output_json_name}"
    )

    return output_data


if __name__ == "__main__":
    parse_dq9_nat_to_json(
        "mon_btldata.nat",
        "dq9_eu_monstres.json"
    )
