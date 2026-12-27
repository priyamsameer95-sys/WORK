"""Editorial answer blocks on existing source URLs. Only the first wave changes here."""
from html import escape as esc

# Keep this module independent of the local review dashboard and the build directory.
# Each topic has a single editorial source of truth, keyed by stable catalog ID.
NOTES = {
    "community-1579": (
        "United Kingdom", "Companies House", "uk-france-company-ids",
        "How do I find a UK company number from a business name?",
        "Search Companies House by name with the q parameter. Check the registered address and company status before saving company_number as text. A name alone can match more than one company.",
        "GET /search/companies?q=Atlas", "items[].title  ·  items[].company_number  ·  items[].company_status",
        "Two results called Atlas may be different companies. Match the registration document to the number, including letters and leading zeros. Keep the API key out of the URL.",
        "https://developer-specs.company-information.service.gov.uk/companies-house-public-data-api/reference/search/search-companies"),
    "api-0170": (
        "France", "Recherche d’Entreprises", "uk-france-company-ids",
        "Should I use SIREN or SIRET to identify a French supplier?",
        "Use the nine-digit SIREN to group records for one legal entity. Use a 14-digit SIRET to identify each establishment. Keep both identifiers as strings.",
        "GET /search?q=La%20Poste&per_page=2&page=1", "SIREN  →  legal unit     SIRET  →  establishment",
        "Two delivery addresses can belong to the same business. Keep one supplier record per SIREN and join delivery locations with their SIRETs.",
        "https://www.data.gouv.fr/dataservices/api-recherche-dentreprises"),
    "world-v3-18c85d892a7206": (
        "Thailand", "Chiang Rai", "chiang-rai-pacitan-data-files",
        "Where can I find a CSV of schools in Mae Sai?",
        "Search the Chiang Rai catalog for สถานศึกษา and check the Mae Sai publisher. Open ข้อมูลและทรัพยากร and select the CSV resource. The search response describes resources. Their URLs lead to the files.",
        "package_search  →  result.results[].resources[]", "format  →  CSV     url  →  download location",
        "Check the year inside the file and confirm its reuse terms. A count of catalog matches cannot tell you the number of schools. File availability has not been tested.",
        "https://chiangrai-local.gdcatalog.go.th/dataset/tbmaesai-educational-institution"),
    "world-v3-0e752ff8355fb8": (
        "Indonesia", "Pacitan", "chiang-rai-pacitan-data-files",
        "How do I find a downloadable education CSV in Pacitan?",
        "Search for Perizinan PAUD in Satu Data Pacitan. Open the education department’s permit oversight entry, choose the CSV resource and preview the column headings before downloading.",
        "GET /api/3/action/package_search?q=Perizinan%20PAUD&rows=5", "result.results[].resources[].format  ·  result.results[].resources[].url",
        "Check the publisher, annual reporting period and Creative Commons Attribution version on the source page. The example locates a file but does not verify that it still downloads.",
        "https://opendata.pacitankab.go.id/dataset/dokumen-pengendalian-dan-pengawasan-perizinan-paud"),
    "world-v3-37f6ec4036ed53": (
        "Kenya", "KeNADA", "kenya-south-africa-survey-access",
        "How can I inspect a Kenyan household survey before requesting the data?",
        "Open study 13 in the Kenya National Data Archive. Use its data dictionary to find HH_Information and read the dwelling questions alongside the questionnaire in Related Materials.",
        "Kenya Integrated Household Budget Survey  →  HH_Information", "i01  ·  i02",
        "The dictionary describes variables. It does not grant access to household responses. Check the KNBS access policy and contact details before requesting any files.",
        "https://statistics.knbs.or.ke/nada/index.php/catalog/13"),
    "world-v3-05a151e1b1debc": (
        "South Africa", "DataFirst", "kenya-south-africa-survey-access",
        "Where can I find the South African General Household Survey questionnaire?",
        "Open DataFirst study 945 for the 2022 General Household Survey. Check Related Materials for the questionnaire and metadata, then use Data Access to review the file conditions.",
        "General Household Survey 2022  →  study 945", "zaf-statssa-ghs-2022-v1",
        "A person file and a household file use different units. Check the unit and corresponding survey weight before calculating a household share. No microdata was accessed.",
        "https://www.datafirst.uct.ac.za/dataportal/index.php/catalog/945"),
    "community-1358": (
        "Brazil", "IBGE", "brazil-argentina-place-codes",
        "Which IBGE field should I use to join Brazilian states to a map?",
        "Use id from the IBGE states endpoint as the join key. Keep sigla for the abbreviation and nome for the display label. São Paulo has id 35 and abbreviation SP.",
        "GET /api/v1/localidades/estados", "id 35  ·  sigla SP  ·  nome São Paulo",
        "If your map also includes other countries, create a local key such as BR-35. The BR prefix is your convention. Check that your map layer uses IBGE state codes.",
        "https://servicodados.ibge.gov.br/api/docs/localidades"),
    "ar-georef": (
        "Argentina", "Georef", "brazil-argentina-place-codes",
        "How do I keep leading zeros in Argentine province codes?",
        "Read id from Georef’s provincias resource as text. Buenos Aires province uses 06. Keep nombre as the map label and preserve the leading zero when importing a CSV.",
        "GET /api/provincias?nombre=Buenos%20Aires", "id 06  ·  nombre Buenos Aires",
        "Check the administrative level first. The province and the autonomous city are different jurisdictions. AR-06 can serve as a local key when you combine countries.",
        "https://datosgobar.github.io/georef-ar-api/quick-start/"),
}


def task_listing(records):
    """Validate the pilot joins and return the public answer index without assigning new URLs."""
    result = []
    for identity, values in NOTES.items():
        row = records[identity]
        country, provider, slug, question, answer, example, fields, caveat, reference = values
        result.append(dict(id=identity, country=country, provider=provider, question=question,
                           answer=answer, example=example, fields=fields, limitation=caveat,
                           url=row["canonicalUrl"], source=row["source"], reference=reference,
                           guide="/directory/guides/"+slug, evidence="Documentation"))
    return result


def answer_block(note):
    country, provider, slug, question, answer, example, fields, caveat, reference = map(esc,note)
    return f"""<article id="answer" class="source-answer" aria-labelledby="task">
<div class="sa-label">{country} &nbsp; / &nbsp; {provider}</div>
<h2 id="task">{question}</h2><p>{answer}</p>
<div class="sa-example"><strong>Example from the documentation</strong>
<code>{example}</code><code>{fields}</code></div>
<p class="sa-limit">{caveat}</p>
<div class="sa-actions"><a class="primary" data-provider href="{reference}">Open provider reference ↗</a>
<a href="/directory/guides/{slug}">Read the field guide →</a></div>
<div class="sa-credit">Usage notes by Common Indices · Based on provider documentation</div>
</article>"""
