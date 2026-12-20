# Common Indices · v1 Alpha

Find public APIs and datasets by topic, place or provider. Search 4,656 API listings and 210,042 datasets, inspect the documentation and try supported requests from your browser.

> **Project status** — With v1 Alpha, we’re about 10% of the way to what we want to build.

[Search](http://localhost:8766/) · [Satellite results](http://localhost:8766/#q=satellite) · [Card library](http://localhost:8766/?library=cards) · [Artwork](http://localhost:8766/?library=art)

## Run the application

Use Python 3.9 or newer and the system curl at `/usr/bin/curl`. Run these commands from a terminal.

```sh
git clone https://github.com/priyamsameer95-sys/WORK.git
cd WORK
python3 -B serve.py
```

Open [localhost on port 8766](http://localhost:8766/). Stop it with Control+C. You can also open [Common-Indices-MVP.html](Common-Indices-MVP.html) offline in a modern browser with WebAssembly and DecompressionStream. The file supports local search, documentation and saved satellite examples. Live requests require the server.

## Try an API

Open [groundwater levels](http://localhost:8766/#q=Groundwater&view=s&id=414). Choose Rajasthan and type Jaipur in **Search records**. Set **Rows** to 4 and press **Run request**. Change the offset to move through the results. **Get code** shows the same request in JavaScript, Python and cURL. Editing an input cancels any outstanding preview and clears the previous result. Typing never sends a provider request.

From a search, select **Try now** to show only APIs with a prepared request. In the [card library](http://localhost:8766/?library=cards), the access filter separates these cases.

| Mode | Listings | What the visitor can do |
| --- | ---: | --- |
| [Editable inputs](http://localhost:8766/?library=cards&access=editable) | 1,231 | Change supported parameters on 1,230 listings or choose a regional FIRMS feed. |
| [Fixed requests](http://localhost:8766/?library=cards&access=fixed) | 126 | Run an example such as a capabilities document or fixed feed. |
| [Bring a URL](http://localhost:8766/?library=cards&access=manual) | 1,161 | Supply a public HTTPS GET endpoint, edit its query and send it directly from this browser. |
| [Provider only](http://localhost:8766/?library=cards&access=docs) | 2,138 | Check access, credentials, special clients, unsupported methods and formats at the source. |

The [tester register](Tester-coverage.csv) accounts for all 4,656 listings. It preserves the source access label for auditing. The app flags conflicting requirements. Of 1,638 marked “No key”, 447 have prepared examples, 1,141 support manual entry and 50 need provider access or a different integration. The other prepared examples cover 113 Australian public banking services with fixed headers and 797 open French registry listings. Totals describe supported request configurations. Availability, data coverage, rate limits and provider permissions can change. A catalog or capabilities response describes available data.

The local server supports 1,433 read-only examples across 1,357 listings. It accepts the listing ID, preset index and declared values. It constructs the URL and headers itself. Requests use public HTTPS destinations, a 1.5 MB response limit and a per-host cooldown. Browser-only requests bypass the local tester, omit cookies, block redirects and require the provider to permit [cross-origin requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS). Keep personal information, keys and other secrets out of all inputs.

## Walk through the product

1. Choose **Satellite** or type a topic. Try **NDVI Patna**, **INSAT rainfall**, **WorldCover** or **उपग्रह**. Results count APIs and datasets separately. Select the dataset count to jump to that section.
2. Open [NASA vegetation measurements](http://localhost:8766/#q=satellite&view=s&id=4652). Compare the Patna example with the cloudy January period. A dash in the filtered column means the sample did not pass the quality rule. Choose Bihar to switch to estimated water loss.
3. Expand the URL, use **Get code** or select **Run request**. The result label distinguishes a saved example from a live response. A current request may refer to historical observations.
4. Open [INSAT file discovery](http://localhost:8766/#q=INSAT+rainfall&view=s&id=70). File records are public. Follow the download guide for access to the underlying files.

## Catalog and evidence

The [satellite source list](source/journey/satellite-links.json) contains 40 link annotations with 31 distinct targets. The [satellite register](Satellite.csv) lists the four added services or feeds, four expanded entries and 18 datasets. Each row has a source and a link to its guide. The [build report](report.json) includes a checksum of the source guide.

- [ORNL products](https://modis.ornl.gov/rst/api/v1/products), [MODIS vegetation scale](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD13Q1) and [water loss units](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MOD16A2GF) support the point examples. The strict NDVI reliability filter comes from the supplied guide.
- [FIRMS](https://firms.modaps.eosdis.nasa.gov/content/active_fire/) regional CSV feeds can be previewed here. [DEA waterbody history](https://knowledge.dea.ga.gov.au/data/product/dea-waterbodies-landsat/) opens at the publisher.
- [Earth Search](https://element84.com/earth-search/), [Copernicus](https://documentation.dataspace.copernicus.eu/APIs/STAC.html) and [MOSDAC](https://www.mosdac.gov.in/downloadapi-manual) separate search from product access. The [INSAT product list](https://www.mosdac.gov.in/docs/INSAT-3DS_Operational_Products_V1.pdf#page=8) supplies the land temperature identifier. [WorldCover](https://esa-worldcover.org/en/data-access) is a map dataset. [DEA Fractional Cover](https://knowledge.dea.ga.gov.au/data/product/dea-fractional-cover-percentiles-landsat/) supplies the example near Canberra.

The directory has 4,656 API and feed listings and 210,042 dataset records. Some services overlap. Labels combine source tags, automated inference and editorial corrections. The [catalog](Catalog.csv) includes evidence for each API. The [build report](report.json) records counts and checksums. The 184 original vector scenes cover 46 topics. They are illustrations, never measurements or provider endorsements.

## Maintaining this release

Read [DESIGN.md](DESIGN.md) for the interface rules. Edit the files in [source/journey](source/journey/) and [source/app/web](source/app/web/). The generated assets in the top directory are replaced during a build.

- Update `overrides.json` by stable listing ID for a title, topic, description or scene correction. Keep `topics.json` in append-only order. Each dataset uses one byte for the topic and variant. Edit `art/` for a topic or run `python3 -B landscape.py` after changing the landscape generator.
- `satellite.py` defines the curated records. `satellite-links.json` stores the PDF links in order. `merge.py` patches existing IDs and extends the Rust search indexes without renumbering earlier links. Once published, changing a key creates a new record. Removing content requires a separate migration. The source snapshot lives inside the standalone HTML.
- `approved-routes.json` pins the original 139 examples for 65 listings. Add new public reads in `directory_routes.py`, `registry_routes.py` or `community_routes.py`. Verify each listing, source, destination, parameters and response type. Use `tester.py` for shared rules. Keep `request_rules.py` and `editor.js` in sync. Never add credentials, private data or write operations. Rebuild and restart the server after changing a request.
- `requests.json` is the compiled list used by the local tester. `routes.json` is a URL-only export. A keyless label alone cannot enable the local relay. `direct.js` implements the separate browser-only form. Use the register to prioritize missing endpoints.
- `samples/` contains the JSON responses captured from the supplied links. The file number matches the annotation number. Use the [review sheet](Satellite.csv) to check updates and keep any newly added or revised URLs covered by tests.
- `DESIGN.md` in the source folder is the editable copy. `build.py` publishes it to this folder. Review changes to pinned totals and stable IDs independently of generated output.

Run these checks from this folder with Python 3.9+, Node.js 18+ and Ruby. The build needs roughly 45 MB of free disk for the replacement standalone file. The release tests do not contact providers.

```sh
cd source/journey
python3 -B build.py --offline
python3 -B -m unittest discover
node test_readings.cjs
ruby test_design.rb < ../../DESIGN.md
```
