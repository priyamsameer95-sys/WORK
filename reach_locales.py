"""Two locally reviewable task guides. Resolve links from the same sources as English."""
from datetime import date

import citations
from discovery_pages import BRAND, SITE, esc, head, link

BASE = "/directory/guides/"
LOCALES = {"uk-france-company-ids": "fr", "brazil-argentina-place-codes": "pt-BR"}
NAMES = {"fr": "Français", "pt-BR": "Português do Brasil"}


def localized_path(slug):
    return BASE + slug + "-" + LOCALES[slug].lower()


def alternates(slug):
    """Include the exact same set of links in the English and translated heads."""
    if slug not in LOCALES:
        return ""
    path = BASE + slug
    targets = (("en", path), (LOCALES[slug], localized_path(slug)), ("x-default", path))
    return "\n".join(f'<link rel="alternate" hreflang="{lang}" href="{SITE}{url}">'
                     for lang, url in targets)


def language_link(slug):
    if slug not in LOCALES:
        return ""
    lang = LOCALES[slug]
    return f'<a lang="{lang}" hreflang="{lang}" href="{localized_path(slug)}">{NAMES[lang]}</a>'


# The examples describe field mappings and documentation. They are not live results.
FR = {
    "title": "Quel identifiant conserver pour un fournisseur français ou britannique ?",
    "answer": (
        "En France, utilisez le SIREN à neuf chiffres pour identifier l’unité légale et le SIRET "
        "à quatorze chiffres pour chaque établissement. Au Royaume-Uni, relevez le champ company_number "
        "de Companies House. Conservez chaque numéro sous forme de texte avec le nom du registre."
    ),
    "topic": "Fichier fournisseurs",
    "skip": "Aller au contenu", "directory": "Annuaire", "search": "Rechercher",
    "review": "Traduction en cours de révision · Exemples tirés de la documentation, sans appel aux API",
    "how": "Vérifier une fiche avant de la fusionner",
    "sources": {
        "api-0170": (
            "France · Recherche d’Entreprises",
            "Recherchez le nom figurant sur la facture. Cette requête publique sans clé demande jusqu’à "
            "deux résultats sur la première page. Vérifiez le SIREN et l’adresse de l’établissement "
            "avant de rattacher une livraison à un compte.",
            "GET /search?q=La%20Poste&per_page=2&page=1",
            "Gardez deux colonnes distinctes pour le SIREN et le SIRET.",
            "Fiche de l’API française", "Notice sur data.gouv.fr",
        ),
        "community-1579": (
            "Royaume-Uni · Companies House",
            "Utilisez le paramètre q pour chercher le nom. L’API exige une clé. Comparez le nom, "
            "l’adresse du siège et le statut de chaque société avec les pièces du fournisseur. "
            "Vérifiez ensuite le numéro d’immatriculation.",
            "GET /search/companies?q=Atlas\nitems[].title\nitems[].company_number\nitems[].company_status",
            "Préservez les lettres et les zéros initiaux du numéro lors de l’import.",
            "Fiche de Companies House", "Champs de la réponse",
        ),
    },
    "case_title": "Deux factures au nom d’Atlas",
    "case": (
        "Exemple fictif. Deux dépôts français ont le même SIREN et des SIRET différents. Vous pouvez "
        "les rattacher à un seul compte fournisseur tout en gardant deux adresses de livraison. "
        "Si deux sociétés britanniques portent le même nom mais ont des numéros d’immatriculation "
        "différents, créez deux fiches distinctes."
    ),
    "check": "Contrôle avant import",
    "steps": (
        ("Compte fournisseur", "Utilisez le couple registre et numéro de l’unité légale."),
        ("Lieu de livraison", "En France, vérifiez le SIRET du site. Au Royaume-Uni, conservez l’adresse du site séparément."),
        ("Numéro manquant", "Mettez la ligne en attente et demandez un justificatif au fournisseur avant toute fusion."),
    ),
    "cite": "Citer ce guide", "credit": "Pour les données, citez aussi le registre consulté.",
    "original": "Sources et conditions d’utilisation", "draft": "Référence du guide Common Indices",
}

PT = {
    "title": "Como vincular estados do Brasil e províncias da Argentina a um mapa?",
    "answer": (
        "Use o código da unidade da Federação do IBGE para o Brasil e o código da província do Georef "
        "para a Argentina. Guarde o código original como texto. Crie uma segunda coluna com o prefixo "
        "do país tanto na planilha quanto na camada do mapa."
    ),
    "topic": "Mapas e códigos territoriais",
    "skip": "Ir para o conteúdo", "directory": "Diretório", "search": "Buscar",
    "review": "Tradução em revisão · Exemplos da documentação, sem consulta às APIs",
    "how": "Preparar os códigos para a junção",
    "sources": {
        "community-1358": (
            "Brasil · IBGE",
            "Consulte a lista de estados e encontre SP no campo sigla. Guarde o valor de id como texto "
            "e use nome para exibir São Paulo com acento. Confira se a camada do mapa usa o código da "
            "unidade da Federação.",
            'GET /api/v1/localidades/estados\nSP → "35" → "BR-35"',
            "Um código de município identifica outro nível territorial.",
            "Ficha da API do IBGE", "São Paulo no IBGE",
        ),
        "ar-georef": (
            "Argentina · Georef",
            "Consulte o recurso provincias e confira o campo nombre. Selecione a província de "
            "Buenos Aires. A Cidade Autônoma de Buenos Aires é uma unidade distinta. Importe o campo "
            "id como texto para preservar o zero inicial.",
            'GET /georef/api/v2.1/provincias\nBuenos Aires → "06" → "AR-06"',
            "Mantenha o nome original em espanhol na legenda, inclusive os acentos de nomes como Córdoba.",
            "Ficha da API Georef", "Documentação do Georef",
        ),
    },
    "case_title": "Por que Buenos Aires ficou em branco?",
    "case": (
        "Se a planilha transformar 06 em 6, a chave AR-6 ficará sem correspondência no mapa, que "
        "espera AR-06. Recupere o código na fonte e refaça a importação como texto. As chaves BR-35 "
        "e AR-06 são locais, criadas para este exemplo. Se o mapa exigir códigos ISO, consulte uma "
        "tabela de correspondência verificada."
    ),
    "check": "Conferir a junção",
    "steps": (
        ("Código de origem", "Preserve 35 para São Paulo e 06 para a província de Buenos Aires."),
        ("Chave do mapa", "Aplique a mesma regra de país e código às duas tabelas. Verifique se há chaves duplicadas na camada geográfica."),
        ("Resultado esperado", "Neste exemplo, cada uma das duas linhas deve encontrar uma única unidade territorial. Revise as linhas sem correspondência antes de somar valores."),
    ),
    "cite": "Citar este guia", "credit": "Para citar os dados, indique também a instituição de origem.",
    "original": "Fontes e termos de uso", "draft": "Referência do guia do Common Indices",
}

COPY = {"fr": FR, "pt-BR": PT}


def _source_section(source, words):
    heading, text, example, note, listing_label, ref_label = words
    listing = link(source["canonical"], listing_label, "primary")
    reference = link(source["reference"], ref_label)
    return f"""<section><h3>{esc(heading)}</h3><p>{esc(text)}</p>
<pre><code>{esc(example)}</code></pre><p class="cmp-note">{esc(note)}</p>
<div class="cmp-links">{listing}{reference}</div></section>"""


def _render(question):
    slug = question["slug"]
    lang = LOCALES[slug]
    copy = COPY[lang]
    path = localized_path(slug)
    sources = {o["id"]: o for o in question["options"]}
    if sources.keys() != copy["sources"].keys() or len(question["options"]) != 2:
        raise ValueError("Review the translated source mapping for " + slug)
    title, answer = copy["title"], copy["answer"]
    day = date.fromisoformat(question["date"])
    entity = {"@type": "Article", "inLanguage": lang, "headline": title, "description": answer,
              "translationOfWork": {"@id": SITE + BASE + slug + "#entity"},
              "author": {"@id": SITE + "/#organization"}, "publisher": {"@id": SITE + "/#organization"},
              "dateModified": day.isoformat(),
              "about": [{"@id": SITE + o["canonical"] + "#entity", "name": o["label"]}
                        for o in sources.values()],
              "citation": [o["reference"] for o in sources.values()]}
    metadata = head(path, title, answer, entity=entity, article=True, language=lang)
    sections = "".join(_source_section(sources[key], words) for key, words in copy["sources"].items())
    checks = "".join(f"<dt>{esc(k)}</dt><dd>{esc(v)}</dd>" for k, v in copy["steps"])
    refs = citations.references(citations.work(title, path, "guide", day.isoformat()),
                                [citations.source(sources[key]["origin"]) for key in copy["sources"]])
    if len(refs) != 3:
        raise ValueError("Missing provider credit for " + slug)
    credits = "".join(f'<p>{esc(ref["formats"]["apa"])}</p>' for ref in refs[1:])
    return f"""<!doctype html><html lang="{lang}"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="same-origin">
{metadata}{alternates(slug)}{citations.meta(title, SITE + path)}
<link rel="stylesheet" href="/directory.css"><link rel="stylesheet" href="/comparison.css">
</head><body class="cmp">
<a class="skip" href="#content">{copy['skip']}</a>
<header><a class="brand" href="/"><img src="/mark.svg" width="28" height="30" alt="">{BRAND}</a>
<nav><a href="/">{copy['search']}</a>
<a lang="en" hreflang="en" href="{BASE}{slug}">English</a></nav></header>
<main id="content" tabindex="-1">
<div class="cmp-trail"><a href="/directory">{copy['directory']}</a><span>/</span>{copy['topic']}</div>
<h1>{esc(title)}</h1><p class="cmp-answer">{esc(answer)}</p>
<div class="cmp-by"><div><strong>{BRAND}</strong><span><time datetime="{day.isoformat()}">{day:%d/%m/%Y}</time></span></div>
<a href="#cite">{copy['cite']}</a></div>
<p class="cmp-note">{copy['review']}</p>
<h2 id="sources">{copy['how']}</h2><div class="cmp-methods">{sections}</div>
<aside class="cmp-warning" id="limitations"><h2>{copy['case_title']}</h2><p>{copy['case']}</p></aside>
<h2 id="check">{copy['check']}</h2><dl>{checks}</dl>
<h2 id="cite">{copy['cite']}</h2><p class="cmp-note">{copy['draft']}</p>
<pre>{esc(refs[0]['formats']['apa'])}</pre><p>{copy['credit']}</p>{credits}
</main><footer><nav><a href="/directory/sources">{copy['original']}</a>
<a lang="en" hreflang="en" href="{BASE}{slug}">English</a></nav></footer></body></html>""".encode()


def pages(questions):
    """Yield localized routes only for English guides included in this build."""
    for question in questions:
        if question["slug"] in LOCALES:
            yield localized_path(question["slug"]), _render(question)
