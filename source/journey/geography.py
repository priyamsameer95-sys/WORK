"""Build the offline country and region facet without changing the packed catalog.

APIs use the listing's declared area, including editorial corrections. A limited
set of community listings without an area have reviewed labels from their
titles and descriptions. Publisher location and hostname are never a fallback.
Dataset labels describe the scope of their source catalog. A Global catalog can
contain very local records. Its label does not assert worldwide observations
for each dataset, or guarantee the availability of a particular country.
Unspecified means the catalog has insufficient evidence for a coverage label.

Multi-area entries belong to all the listed areas. Treat the first code and
the additional codes equally. Neither a region nor Global implies membership
of every individual country within it.
"""

import base64
from collections import defaultdict
import gzip
from itertools import groupby
import json
from pathlib import Path
import re


# Reviewed community-N service IDs. Include concrete subjects (e.g. city data),
# not language, company origin, upstream provider or a place in a brand name.
# Keep these tied to their source descriptions via test_geography.py.
_REVIEWED = {
    "Africa": (265, 1075, 1908, 1912),
    "Argentina": (1512,),
    "Asia": (1893,),
    "Australia": (
        1019, 1385, 1511, 1513, 1536, 1542, 1548, 1556, 1557, 1840, 1896, 2223, 2327, 2355,
        2395, 2502,
    ),
    "Austria": (282, 1514),
    "Bangladesh": (1322,),
    "Belgium": (199, 211, 1160, 1515, 2549),
    "Brazil": (
        247, 413, 822, 823, 1016, 1025, 1101, 1327, 1358, 1406, 1430, 1440, 1446, 1447, 1448,
        1449, 1451, 1465, 1478, 1510, 1566, 1951, 2240, 2474, 2568, 2616, 2617, 2719,
    ),
    "Canada": (
        219, 504, 1019, 1443, 1452, 1462, 1516, 1570, 1603, 1611, 1644, 1684, 1891, 1914, 1922,
        2011, 2334, 2502, 2532, 2534, 2565, 2575, 2578, 2758, 2759, 2760, 2761, 2765,
    ),
    "Cape Verde": (2408,),
    "China": (976, 1028, 1911),
    "Colombia": (1517,),
    "Costa Rica": (1409,),
    "Cyprus": (1518,),
    "Czechia": (272, 1461, 1519, 2554, 2647, 2678),
    "Denmark": (963, 1331, 1520, 2221, 2475),
    "Egypt": (1134,),
    "Estonia": (198, 1521),
    "Europe": (
        97, 214, 292, 979, 984, 995, 1328, 1403, 1444, 1650, 1867, 1891, 1968, 2244, 2350, 2359,
        2374, 2523, 2730,
    ),
    "European Union": (
        208, 209, 210, 217, 264, 481, 487, 488, 489, 504, 505, 1024, 1029, 1034, 1066, 1103,
        1109, 1439, 1482, 1490, 1571, 1577, 1640, 1641, 1884, 1925, 2142, 2491,
    ),
    "Finland": (987, 1457, 1522, 2221, 2556, 2715),
    "France": (
        206, 261, 505, 958, 1317, 1335, 1425, 1459, 1508, 1523, 1559, 1567, 1850, 1868, 1877,
        2529, 2551, 2558, 2566, 2587, 2726,
    ),
    "Germany": (
        282, 967, 1160, 1454, 1503, 1509, 1524, 1559, 1584, 1693, 1868, 1878, 1882, 1883, 1884,
        2221, 2541, 2550, 2557, 2559,
    ),
    "Ghana": (1576,),
    "Global": (
        267, 268, 278, 969, 980, 993, 995, 1030, 1330, 1334, 1338, 1339, 1343, 1394, 1431, 1439,
        1489, 1492, 1601, 1638, 1682, 1816, 1823, 1885, 1895, 1929, 1931, 1945, 2003, 2079,
        2099, 2336, 2387, 2403, 2480, 2487, 2489, 2497, 2504, 2509, 2524, 2525, 2632, 2706,
        2717, 2729, 2733, 2740, 2742, 2744, 2748,
    ),
    "Greece": (1341, 1525),
    "Hong Kong": (1357, 2408, 2720),
    "Hungary": (250, 2552),
    "Iceland": (2515,),
    "India": (218, 1019, 1096, 1153, 1392, 1417, 1846, 2473),
    "Indonesia": (167, 1527, 1605),
    "Ireland": (1019, 1528, 2530),
    "Italy": (982, 1438, 1529, 1559, 2235),
    "Japan": (240, 1028, 1067, 1379, 1504),
    "Jordan": (1134,),
    "Latvia": (198,),
    "Lithuania": (198, 1531),
    "Luxembourg": (1532,),
    "Malaysia": (1442, 1625),
    "Mexico": (1390, 1410, 1533, 1534, 2490),
    "Mongolia": (1110,),
    "Multiple regions": (271, 287, 288, 1049, 1408, 1852, 1909, 1949, 2482, 2485, 2527),
    "Netherlands": (970, 1160, 1402, 1411, 1535, 2573, 2574, 2722),
    "New Zealand": (1019, 1537, 2502, 2548, 2766),
    "Nigeria": (1079,),
    "North America": (2756,),
    "Norway": (1538, 1567, 1944, 2221, 2564),
    "Pakistan": (459, 1681, 1872),
    "Peru": (1500, 1539),
    "Philippines": (1602,),
    "Poland": (203, 251, 1455, 1456, 1540, 1894, 2228),
    "Portugal": (1391, 1541, 1880, 2561, 2636, 2721),
    "Romania": (227, 252, 1543),
    "Russia": (225, 290, 293, 1683, 1919),
    "Rwanda": (1416,),
    "Saudi Arabia": (1544, 1887),
    "Senegal": (1842,),
    "Singapore": (1083, 1395, 1545, 2519),
    "Slovakia": (1546,),
    "Slovenia": (1547,),
    "South Korea": (1559, 1888, 2358, 2723),
    "Spain": (253, 504, 1024, 1445, 1466, 1467, 1549, 1558, 1559, 2569, 2709),
    "Sri Lanka": (1604,),
    "Sweden": (1167, 1550, 1942, 2221, 2475, 2570),
    "Switzerland": (282, 1551, 2571, 2572),
    "Taiwan": (1552, 1972),
    "Thailand": (1386, 1553, 1889),
    "Türkiye": (466, 483, 500, 1502),
    "Ukraine": (254, 260, 1458),
    "United Arab Emirates": (1017,),
    "United Kingdom": (
        166, 223, 241, 264, 297, 487, 972, 988, 994, 1019, 1029, 1041, 1048, 1066, 1103, 1109,
        1177, 1325, 1382, 1441, 1490, 1491, 1554, 1559, 1567, 1577, 1579, 1580, 1581, 1589,
        1590, 1593, 1631, 1658, 1862, 1924, 1939, 1946, 1948, 2142, 2199, 2226, 2248, 2369,
        2491, 2502, 2514, 2534, 2544, 2546, 2563, 2576, 2614, 2622, 2637, 2725, 2764,
    ),
    "United States": (
        255, 290, 295, 298, 437, 491, 495, 497, 498, 499, 501, 502, 503, 504, 956, 964, 966,
        981, 989, 992, 994, 997, 1001, 1003, 1007, 1010, 1015, 1019, 1022, 1023, 1025, 1028,
        1033, 1034, 1038, 1041, 1043, 1052, 1055, 1072, 1085, 1088, 1098, 1112, 1115, 1117,
        1122, 1123, 1124, 1130, 1135, 1143, 1284, 1349, 1422, 1428, 1435, 1437, 1439, 1450,
        1453, 1460, 1463, 1464, 1468, 1469, 1470, 1473, 1474, 1475, 1477, 1479, 1480, 1481,
        1483, 1487, 1488, 1490, 1493, 1505, 1506, 1507, 1555, 1560, 1561, 1563, 1565, 1568,
        1569, 1573, 1574, 1577, 1582, 1583, 1585, 1587, 1588, 1594, 1613, 1614, 1616, 1627,
        1628, 1643, 1684, 1686, 1688, 1689, 1691, 1815, 1821, 1844, 1853, 1859, 1864, 1865,
        1866, 1881, 1891, 1895, 1907, 1913, 1918, 1920, 1921, 1923, 1936, 1969, 1970, 1971,
        1973, 2008, 2011, 2140, 2205, 2210, 2244, 2408, 2495, 2499, 2501, 2502, 2520, 2532,
        2534, 2542, 2547, 2553, 2555, 2560, 2562, 2567, 2577, 2579, 2620, 2621, 2626, 2628,
        2630, 2633, 2638, 2652, 2718, 2731, 2746, 2752, 2757, 2762, 2763, 2771,
    ),
    "Vietnam": (266,),
}

_ALIASES = {
    "Australia": ["AU"],
    "Brazil": ["Brasil"],
    "Canada": ["CA"],
    "Cape Verde": ["Cabo Verde"],
    "Czechia": ["Czech Republic"],
    "European Union": ["EU"],
    "France": ["FR"],
    "Germany": ["Deutschland", "DE"],
    "Global": ["Worldwide"],
    "India": ["Bharat", "भारत", "IN"],
    "New Zealand": ["NZ"],
    "South Korea": ["Republic of Korea"],
    "Türkiye": ["Turkey", "Turkiye"],
    "United Arab Emirates": ["UAE"],
    "United Kingdom": ["UK", "GB", "Great Britain"],
    "United States": ["US", "USA", "United States of America"],
    "Unspecified": ["Unknown", "Unreported"],
}


def _areas(area):
    # Subnational labels in these sources use "country – subdivision".
    name = (area or "").split(" – ", 1)[0].strip()
    if name == "Australia and New Zealand":
        return ("Australia", "New Zealand")
    if name == "EU":
        return ("European Union",)
    return (name or "Unspecified",)


def _api_areas(head):
    overrides = json.loads(Path(__file__).with_name("overrides.json").read_text(encoding="utf-8"))
    reviewed = defaultdict(list)
    for label, ids in _REVIEWED.items():
        for service in ids:
            reviewed[f"community-{service}"].append(label)
    for row in head:
        service = row[0]
        area = overrides.get(service, {}).get("region") or row[3]
        if service == "sat-firms" and area == "Multiple regions":
            # The listing explicitly enumerates its three regional downloads.
            yield ("Multiple regions", "South Asia", "Europe", "Australia", "New Zealand")
        elif not area and service in reviewed:
            yield tuple(reviewed[service])
        else:
            yield _areas(area)


def build_geography(packed):
    """Return JSON-ready facets keyed by zero-based search result positions.

    names[code] is the display label. api contains one base64-encoded byte per
    service. datasets uses ordered [endExclusive, code] runs. Secondary maps
    associate a stringified position with any extra codes for that record.
    """
    def read(key):
        return json.loads(gzip.decompress(base64.b64decode(packed[key])))

    apis = list(_api_areas(read("head")))
    catalogs = {k: _areas(v.get("area")) for k, v in read("cats").items()
                if v["section"] == "Datasets"}
    labels = {label for group in apis for label in group}
    labels.update(label for group in catalogs.values() for label in group)
    reserved = ["Unspecified", "Global"]
    names = reserved + sorted(labels.difference(reserved))
    codes = {name: n for n, name in enumerate(names)}

    def extra(position, group, index):
        if len(group) > 1:
            index[str(position)] = [codes[label] for label in group[1:]]

    secondary = {"api": {}, "datasets": {}}
    for i, group in enumerate(apis):
        extra(i, group, secondary["api"])
    api = bytes(codes[group[0]] for group in apis)

    # Read actual row order. Catalog metadata is not ordered by dataset ID.
    def dataset_groups():
        count = sum(bool(re.fullmatch(r"d[0-9]+", key)) for key in packed)
        for i in range(count):
            for row in read(f"d{i}"):
                yield catalogs[row[0]]

    runs = []
    end = 0
    for group, records in groupby(dataset_groups()):
        for _ in records:
            extra(end, group, secondary["datasets"])
            end += 1
        runs.append([end, codes[group[0]]])

    return {
        "names": names,
        "aliases": {name: _ALIASES.get(name, []) for name in names},
        "api": base64.b64encode(api).decode("ascii"),
        "datasets": runs,
        "secondary": secondary,
    }
