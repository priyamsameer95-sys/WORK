"""Protocol reading notes, scoped strictly to the private review report."""

from urllib.parse import urlsplit

# A response diagram explains how to evaluate a candidate without presenting
# invented observations. None of this material qualifies a listing for release.
PROTOCOLS = {
    "ArcGIS REST": (
        [
            ("folders", "Top-level directory names"),
            ("services[].name", "Service path"),
            ("services[].type", "Map, feature or other service"),
        ],
        "Identify which public layers could support a local base map.",
        "Compare service paths between releases to flag renamed layers before refreshing a map.",
    ),
    "CKAN Action API": (
        [
            ("success", "Check the operation result"),
            ("result.count", "Number of matches"),
            ("result.results[].resources", "Links and formats per package"),
        ],
        "Find packages with downloadable tables in the subject area.",
        "Compare resource formats and license fields before scheduling a catalog import.",
    ),
    "Explore API v2.1": (
        [
            ("total_count", "Matches for the query"),
            ("results[].dataset_id", "Dataset identifier"),
            ("results[].fields", "Column definitions"),
        ],
        "Locate tables that include the required geographic dimensions.",
        "Use field names and types to plan a schema comparison between releases.",
    ),
    "OGC API Features": (
        [
            ("collections[].id", "Collection identifier"),
            ("extent", "Spatial and temporal coverage if declared"),
            ("links", "Available formats and relations"),
        ],
        "Find collections whose geographic footprint overlaps the study area.",
        "Identify supported distribution formats before choosing a map client.",
    ),
    "SDMX REST": (
        [
            ("ID", "Statistical flow or structure code"),
            ("Name", "Published label"),
            ("agencyID", "Maintaining organization"),
        ],
        "Locate statistical series and their maintaining agency.",
        "Compare classification codes before joining indicators from different publications.",
    ),
    "PxWeb API v1": (
        [
            ("dbid or id", "Database or node identifier"),
            ("text", "Display label"),
            ("type", "Folder or table where provided"),
        ],
        "Identify tables with a suitable breakdown by region or year.",
        "Inspect the available categories before drafting a table extract.",
    ),
    "SpatioTemporal Asset Catalog": (
        [
            ("id", "Catalog or collection key"),
            ("links", "Linked catalogs and items"),
            ("assets", "Files referenced by an item"),
        ],
        "Find imagery covering a survey area and date range.",
        "Compare asset formats before choosing a remote-sensing workflow.",
    ),
    "Socrata Discovery API": (
        [
            ("metadata.domain", "Confirm the publishing domain"),
            ("resource.id", "Dataset identifier"),
            ("resource.columns_field_name", "Machine-readable field names"),
        ],
        "Check for datasets published by the requested agency.",
        "Identify field changes before updating a feed that reads the agency’s tables.",
    ),
}


def annotate(r):
    if r.get("status") != "hold":
        return
    r["verification"] = r["reason"]
    protocol = r.get("protocol")
    if protocol not in PROTOCOLS:
        return
    fields, first, second = PROTOCOLS[protocol]
    if "package_list" in r["endpoint"]:
        fields = [("success", "Operation result"), ("result[]", "Package identifiers")]
    if "wis2" in r["endpoint"].lower():
        first = "Locate weather discovery metadata for the listed node."
        second = "Identify distribution links and review the data policy for each weather product."
    r["uses"] = [first, second]
    r["inputs"] = [urlsplit(r["endpoint"]).path]
    r["outputs"] = [name for name, label in fields]
    r["steps"] = [
        "Confirm the current official address for " + r["provider"] + ".",
        "Obtain a valid public response, check the operation and document the terms before listing.",
    ]
    r["caution"] = (
        "This describes the protocol only. The provider response is unconfirmed."
    )
    r["visual"] = dict(
        type="structure",
        title=protocol + " · expected fields",
        items=fields,
        source=r["docs"],
        note=r["caution"],
    )


EXAMPLES = {
    594: (
        "Compare the Aerial_2025 service footprint with the published zoning layers before an imagery review.",
        "Locate the WetlandsOrdinance map and check how its scale compares with Land_Use_Zoning.",
    ),
    816: (
        "Find the CountyOwnedLands service and inspect its parcel layer definitions.",
        "Compare the Adaptation_Action_Areas and CurrentProjects service extents when planning a county project map.",
    ),
    2310: (
        "Find the 50K and 100K integrated geology layers and choose an appropriate map scale.",
        "Check the projection for the SERV_GEOLOGIA_FALLAS service before overlaying mapped faults on a base map.",
    ),
    2385: (
        "Locate the SERV_ESTUDIO_SUELO soil study map and compare its footprint with the study area.",
        "Inspect the WGS84 mining cadastre before combining its boundaries with regional geology.",
    ),
}


def edit(r):
    i = r["row"]
    if i in EXAMPLES and r.get("status") == "ready":
        r["uses"] = list(EXAMPLES[i])
        r["summary"] = {
            594: "Browse Volusia County aerial imagery, zoning maps and wetland boundaries. The root directory lists 24 services in addition to two folders.",
            816: "Find county land, current projects and adaptation areas among 70 top-level service entries and 19 folders.",
            2310: "Explore Peru’s integrated geology at two scales, mapped faults and mining areas through 44 top-level service entries.",
            2385: "Locate soil studies, mining boundaries and geochemical maps among 72 top-level service entries.",
        }[i]
    if i in (457, 460):
        r["summary"] += " The table breaks down the results by " + (
            "age group." if i == 457 else "sex."
        )
    if i in (488, 489, 490, 492):
        r["summary"] += " Values are monthly." if i < 490 else " Values are annual."
    if i in (1688, 2439):
        r["summary"] = r["summary"].replace(
            "The OGC response", "The " + r["country"] + " weather node"
        )
    if i == 409:
        r["summary"] = (
            "Compare daily passenger trips on Malaysian bus and rail services, including the Ampang LRT line shown below."
        )
    if i == 569:
        r["summary"] = (
            "Find city boundaries, brush pickup areas and parks in Pflugerville’s map directory. The example links to the city limits layer."
        )
    if i == 592:
        r["summary"] = (
            "Explore state expenses and vendor payments. The Alaska catalog listed 34 datasets when checked."
        )
    if r.get("registryId") == "cdi99994253":
        # The Water service credits Whangarei District Council. The registry
        # expanded WDC to a different council.
        r["provider"] = "Whangārei District Council"
        r["title"] = "Whangārei District Council GIS services"
        r["tags"] = ["GIS", "WDC", "Whangarei", "Whangārei"]
        r["summary"] = (
            "Browse the Whangārei map directory. The Water service lists water points, "
            "backflow devices and bores. The council credits this service under CC BY 4.0."
        )
        r["uses"][1] = (
            "Compare Whangārei service paths between snapshots to detect renamed layers before updating a GIS project."
        )
        r["evidence"].append(
            dict(
                label="Council credit and Water service terms",
                url="https://geo.wdc.govt.nz/server/rest/services/Water/MapServer",
            )
        )
    if (
        r.get("status") == "ready"
        and r.get("registryId")
        and r.get("scope") == "Catalog metadata only"
    ):
        r["source"] = r["endpoint"]
