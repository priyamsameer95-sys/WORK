"""Closed, verified read-only request bodies for selected public service IDs.

The request endpoint remains the exact URL in the original service record.
SOAP operations and inputs follow each provider's published WSDL. No user
values are interpolated. Only the preset index is a runtime input.
"""
import json


def _soap(label, action, payload):
    return {
        "label": label,
        "headers": {"Content-Type": "text/xml; charset=utf-8", "SOAPAction": f'"{action}"'},
        "body": ('<?xml version="1.0" encoding="utf-8"?>'
                 '<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">'
                 f'<soap:Body>{payload}</soap:Body></soap:Envelope>'),
        "format": "xml",
    }


def _json(label, payload):
    return {"label": label, "headers": {"Content-Type": "application/json"},
            "body": json.dumps(payload, separators=(",", ":")), "format": "json"}


POST_READS = {
    "api-0096": [
        _soap(currency, "http://www.cba.am/ExchangeRatesLatestByISO",
              '<ExchangeRatesLatestByISO xmlns="http://www.cba.am/">'
              f'<ISO>{currency}</ISO></ExchangeRatesLatestByISO>')
        for currency in ("USD", "EUR")
    ],
    "api-0138": [
        _json(country, {"query": f"buyer-country = {iso}",
                        "fields": ["publication-number", "publication-date"],
                        "page": 1, "limit": 5})
        for country, iso in (("France", "FRA"), ("Germany", "DEU"))
    ],
    "api-0139": [
        _soap(country + " · 3 June 2024",
              "urn:ec.europa.eu:taxud:tedb:services:v1:VatRetrievalService/RetrieveVatRates",
              '<s:retrieveVatRatesReqMsg xmlns:s="urn:ec.europa.eu:taxud:tedb:services:v1:IVatRetrievalService" '
              'xmlns="urn:ec.europa.eu:taxud:tedb:services:v1:IVatRetrievalService:types">'
              f'<memberStates><isoCode>{iso}</isoCode></memberStates>'
              '<situationOn>2024-06-03</situationOn></s:retrieveVatRatesReqMsg>')
        for country, iso in (("Germany", "DE"), ("Luxembourg", "LU"))
    ],
    "api-0174": [
        _soap(currency, "http://www.nbg.ge/GetCurrentRates",
              '<GetCurrentRates xmlns="http://www.nbg.ge/">'
              f'<Currencies>{currency}</Currencies></GetCurrentRates>')
        for currency in ("USD", "EUR")
    ],
    "api-0236": [
        _soap(day, "http://web.cbr.ru/GetCursOnDateXML",
              '<GetCursOnDateXML xmlns="http://web.cbr.ru/">'
              f'<On_date>{day}T00:00:00</On_date></GetCursOnDateXML>')
        for day in ("2024-06-04", "2024-06-05")
    ],
}

POST_URLS={
    'api-0096':'https://api.cba.am/exchangerates.asmx',
    'api-0138':'https://api.ted.europa.eu/v3/notices/search',
    'api-0139':'https://ec.europa.eu/taxation_customs/tedb/ws/',
    'api-0174':'https://services.nbg.gov.ge/Rates/Service.asmx',
    'api-0236':'https://www.cbr.ru/DailyInfoWebServ/DailyInfo.asmx',
}

def reviewed_post(p):
    """The server accepts a preset number only. Match every part of a read to the source."""
    return (p.get('method')=='POST' and not p.get('fields') and
            any(p.get('url')==POST_URLS[sid] and all(p.get(k)==v for k,v in option.items())
                for sid,options in POST_READS.items() for option in options))
