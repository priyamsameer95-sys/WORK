"""Conservative multilingual catalog phrases for retrieval and interpretation.

Each row starts with the English rendering. Underscores delimit words in a
source phrase. Keep original queries available as a parallel recall channel.
No listing identifiers, learned rankings, or graded queries are stored here.
"""

import re
import unicodedata as ud


# French, Spanish, German, Portuguese, Italian, Hindi, Korean and Japanese,
# plus a few common additional forms. These are concepts, not whole questions.
_CONCEPTS = """
weather forecast|prévisions_météo prévisions_météorologiques pronóstico_del_tiempo previsión_meteorológica wettervorhersage wetterprognose previsão_do_tempo previsioni_del_tempo previsioni_meteo मौसम_पूर्वानुमान 일기예보 天気予報
weather|météo météorologique meteorología meteorológico wetter meteorologia tempo_atmosférico मौसम मौसम_की_जानकारी 날씨 기상 天気 気象
forecast|prévisions prévision pronóstico pronósticos previsão previsões previsioni vorhersage पूर्वानुमान 예보 予報
climate|climat climatique climatico klima जलवायु 기후 気候
climate change|changement_climatique cambio_climático klimawandel mudanças_climáticas cambiamento_climatico जलवायु_परिवर्तन 기후변화 気候変動
rainfall|pluie pluies précipitations pluviométrie lluvia lluvias precipitación precipitaciones regen niederschlag niederschläge chuva chuvas precipitação pioggia precipitazioni वर्षा बारिश बरसात 강수량 강우량 降水量 雨量
temperature|température températures temperatura temperaturas lufttemperatur temperatur temperaturen तापमान 기온 온도 気温 温度
wind|vent viento ventos vento 바람 風
wind speed|vitesse_du_vent velocidad_del_viento windgeschwindigkeit velocidade_do_vento velocità_del_vento पवन_गति 풍속 風速 हवा_की_गति
humidity|humidité humedad luftfeuchtigkeit umidade umidità आर्द्रता 습도 湿度
air quality|qualité_de_l_air calidad_del_aire luftqualität qualidade_do_ar qualità_dell_aria वायु_गुणवत्ता हवा_की_गुणवत्ता 대기질 空気質
air pollution|pollution_atmosphérique contaminación_del_aire luftverschmutzung poluição_do_ar inquinamento_atmosferico वायु_प्रदूषण 대기오염 大気汚染
pollution|contaminación verschmutzung poluição inquinamento प्रदूषण 오염 汚染
carbon dioxide|dioxyde_de_carbone dióxido_de_carbono kohlendioxid anidride_carbonica कार्बन_डाइऑक्साइड 이산화탄소 二酸化炭素
emissions|émissions emisiones emissionen emissões emissioni उत्सर्जन 배출량 排出量
earthquake|séisme séismes tremblement_de_terre tremblements_de_terre terremoto terremotos sismo sismos erdbeben terremoti भूकंप भूकम्प 지진 地震
flood|inondation inondations inundación inundaciones hochwasser überschwemmungen inundações alluvioni बाढ़ 홍수 洪水
wildfire|feux_de_forêt incendies_de_forêt incendios_forestales waldbrände incêndios_florestais incendi_boschivi जंगल_की_आग 산불 山火事
forest|forêt forêts bosque bosques wald wälder florestas foreste वन 숲 森林
water|eau eaux agua wasser água acqua पानी जल 물 水
drinking water|eau_potable agua_potable trinkwasser água_potável acqua_potabile पेयजल पीने_का_पानी 식수 飲料水
drinking fountains|fontaines_à_boire fontaines_d_eau_potable fuentes_de_agua_potable trinkbrunnen bebedouros fontanelle 음수대 水飲み場
groundwater|eaux_souterraines nappes_phréatiques agua_subterránea aguas_subterráneas grundwasser águas_subterrâneas acque_sotterranee भूजल भू_जल 지하수 地下水
levels|niveaux niveau niveles nivel wasserstände pegelstände níveis livelli स्तर 수위 水位
river|rivière rivières fleuve fleuves río ríos fluss fiumi नदी नदियाँ 河川
ocean|océan océans océano océanos ozean oceani महासागर 해양 海洋
tide|marée marées mareas gezeiten marés maree ज्वार 조수 潮汐
high tide|marée_haute marées_hautes pleamar maré_alta alta_marea 만조 満潮
height|hauteur hauteurs altura alturas höhe höhen altezza ऊंचाई ऊँचाई 높이 高さ
sunrise|lever_du_soleil salida_del_sol sonnenaufgang nascer_do_sol alba_del_sole सूर्योदय 일출 日の出
sunset|coucher_du_soleil puesta_del_sol sonnenuntergang pôr_do_sol tramonto सूर्यास्त 일몰 日の入り
solar|solaire sonneneinstrahlung solare सौर 태양 太陽
energy|énergie energía energie energia ऊर्जा 에너지 エネルギー
electricity|électricité electricidad strom elektrizität eletricidade elettricità बिजली विद्युत 전기 電力
electricity prices|prix_de_l_électricité precios_de_la_electricidad strompreise preços_da_eletricidade prezzi_dell_elettricità बिजली_की_कीमतें 전기요금 電気料金
fuel|carburant carburants combustible_de_vehículos combustibles kraftstoff kraftstoffe treibstoff combustíveis carburanti ईंधन 연료 燃料
gasoline|gasolina benzin benzina पेट्रोल 휘발유 ガソリン
price|prix precio precios preis preise preço preços prezzo prezzi कीमत कीमतें दाम भाव मूल्य 가격 価格
waste|déchet déchets residuos abfall abfälle müll resíduos lixo rifiuti कचरा अपशिष्ट 폐기물 廃棄物 ごみ
recycling|recyclage reciclaje reciclagem riciclaggio पुनर्चक्रण 재활용 リサイクル
transport|transporte verkehr trasporto trasporti परिवहन 교통 交通
bus|autobus autobús autobuses ônibus बस बसें 버스 バス
bus stop|arrêt_de_bus arrêts_de_bus paradas_de_autobús parada_de_autobús bushaltestellen bushaltestelle paradas_de_ônibus fermate_degli_autobus बस_स्टॉप बस_अड्डा 버스정류장 버스_정류장 バス停
schedule|horaires horarios horario fahrplan fahrpläne horários horário orari समय_सारणी समयसारणी 시간표 時刻表
stop|arrêts haltestellen paradas fermate 정류장 停留所
train|trenes züge trens treno treni ट्रेन रेलगाड़ी 기차 열차 列車 電車
railway|ferroviaire ferrocarril eisenbahn ferrovias ferrovia रेलवे रेल 철도 鉄道
subway|métro u_bahn ubahn metrô metropolitana मेट्रो 지하철 地下鉄
station|gare gares estación estaciones bahnhof bahnhöfe estação estações stazione stazioni स्टेशन 역 駅
passenger|passagers voyageurs pasajeros fahrgäste passageiros passeggeri यात्री यात्रियों 승객 乗客
ridership|fréquentation_des_transports fahrgastzahlen 승하차인원 乗降客数
bicycle|vélo vélos bicyclette bicyclettes bicicletas bicicleta fahrrad fahrräder biciclette साइकिल 자전거 自転車
bicycle routes|pistes_cyclables pistes_ciclables itinéraires_cyclables carriles_bici rutas_ciclistas radwege fahrradwege ciclovias piste_ciclabili साइकिल_मार्ग 자전거도로 自転車道
bicycle parking|arceaux_à_vélos stationnement_vélo aparcamientos_de_bicicletas fahrradstellplätze bicicletários parcheggi_per_biciclette 자전거보관소 駐輪場
route|itinéraire itinéraires ruta rutas strecke strecken rotas percorsi मार्ग 경로 노선 経路 路線
parking|stationnement estacionamiento parkplätze parkplatz estacionamento parcheggio पार्किंग 주차장 駐車場
car|voiture voitures coches automóviles carro carros automóvel automobili कार 자동차 自動車
traffic|trafic tráfico trânsito traffico यातायात 交通量
road|rue rues carretera carreteras calle calles straße straßen ruas estradas strada strade सड़क सड़कों 도로 道路
airport|aéroport aéroports aeropuerto aeropuertos flughafen flughäfen aeroporto aeroportos aeroporti हवाई_अड्डा हवाईअड्डा 공항 空港
flight|vols_aériens vuelo vuelos flüge voos voli उड़ान उड़ानें 항공편 フライト
aircraft|avions aviones flugzeuge aeronaves aeromobili विमान 항공기 航空機
wheelchair|fauteuil_roulant fauteuils_roulants silla_de_ruedas rollstuhl cadeira_de_rodas sedia_a_rotelle व्हीलचेयर 휠체어 車椅子
accessibility|accessibilité accesibilidad barrierefreiheit acessibilidade accessibilità 접근성 バリアフリー
amenities|équipements instalaciones comodidades सुविधाएँ 편의시설 편의_시설 付帯設備
elevator|ascenseur ascenseurs ascensores aufzüge elevadores ascensori लिफ्ट 엘리베이터 エレベーター
restroom|toilettes aseos toiletten banheiros bagni शौचालय 화장실 トイレ
population|población bevölkerung população popolazione जनसंख्या आबादी 인구 人口
census|recensement censo censimento volkszählung जनगणना 인구조사 国勢調査
household|ménage ménages hogares haushalt haushalte domicílios famiglie परिवार_इकाई 가구 世帯
women|femmes mujeres frauen mulheres donne महिलाएं महिलाएँ महिलाओं 여성 女性
female|féminin féminine femenina weiblich feminina femminile महिला
male|masculin masculino männlich maschile पुरुष 남성 男性
children|enfants niños kinder crianças bambini बच्चे बच्चों 아동 子供
age|âge edad altersgruppe idade età आयु उम्र 연령 年齢
gender|sexe género geschlecht gênero sesso लिंग 성별 性別
birth|naissance naissances nacimiento nacimientos geburt geburten nascimento nascimentos nascita जन्म 출생 出生
life expectancy|espérance_de_vie esperanza_de_vida lebenserwartung expectativa_de_vida esperança_de_vida speranza_di_vita जीवन_प्रत्याशा 기대수명 平均余命
mortality|mortalité mortalidad sterblichkeit mortalidade mortalità मृत्यु_दर 사망률 死亡率
health|santé salud gesundheit saúde salute स्वास्थ्य 보건 건강 健康
hospital|hôpital hôpitaux hospitales krankenhaus krankenhäuser hospitais ospedali अस्पताल 병원 病院
disease|maladie maladies enfermedades krankheiten doenças malattie रोग बीमारी 질병 疾病
malaria|paludisme paludismo मलेरिया 말라리아 マラリア
incidence|incidencia inzidenz incidência incidenza 발생률 罹患率
education|éducation educación bildung educação istruzione शिक्षा 교육 教育
school|école écoles escuela escuelas schule schulen escola escolas scuola scuole विद्यालय स्कूल 학교 学校
university|université universités universidades universidad universität universitäten universidade università विश्वविद्यालय 대학 大学
students|élèves étudiants estudiantes schüler studierende alunos studenti छात्र छात्रों विद्यार्थी 학생 学生
employment|emploi empleo beschäftigung emprego occupazione रोजगार रोज़गार 고용 雇用
unemployment|chômage desempleo arbeitslosigkeit desemprego disoccupazione बेरोजगारी बेरोज़गारी 실업 失業
income|revenu revenus ingresos einkommen renda reddito आय 소득 所得
poverty|pauvreté pobreza armut povertà गरीबी 빈곤 貧困
housing|logement logements vivienda viviendas wohnraum habitação abitazioni आवास 주택 住宅
crime|criminalité delincuencia delitos kriminalität criminalidade reati अपराध 범죄 犯罪
government|gouvernement gobierno regierung governo सरकार सरकारी 정부 政府
official|officiel officielle oficiales oficial amtlich offiziell ufficiale आधिकारिक 공식 公式
district|distrito distritos bezirk bezirke distretto distretti जिला जिले ज़िले जिलों जनपद 자치구
city|ville villes ciudad ciudades stadt städte cidade cidades città शहर नगर शहरों 도시 都市
country|pays país países paese paesi देश 국가 国別
category|catégorie catégories categoría categorías kategorie kategorien categoria categorias categorie श्रेणी प्रकार 유형 分類
postal code|code_postal codes_postaux código_postal códigos_postales postleitzahl postleitzahlen código_de_endereçamento_postal codice_postale पिन_कोड पिनकोड डाक_कोड 우편번호 郵便番号
address|adresse adresses direcciones anschrift endereço endereços indirizzo पते डाक_पता 주소 住所
location|emplacement géolocalisation ubicación ubicaciones standort standorte localização posizione स्थानीयकरण स्थान 위치 位置
map|carte_géographique mapas mapa landkarte mappa mappe नक्शा मानचित्र 지도 地図
bank|banque banques बैंक बैंकों 은행 銀行
branch|ब्रांच शाखा शाखाओं
bank branch|agence_bancaire sucursal_bancaria bankfiliale agência_bancária filiale_bancaria बैंक_शाखा बैंक_की_शाखा 은행지점 銀行支店
world bank|banque_mondiale banco_mundial weltbank banca_mondiale विश्व_बैंक 세계은행 世界銀行
currency|monnaie divisa divisas währung moedas valuta मुद्राएँ मुद्रा 통화 通貨
exchange rate|taux_de_change tipo_de_cambio tipos_de_cambio wechselkurs wechselkurse taxa_de_câmbio tasso_di_cambio विनिमय_दर 환율 為替レート
inflation|inflación inflação inflazione मुद्रास्फीति महंगाई 인플레이션 インフレ
economy|économie economía wirtschaft economia अर्थव्यवस्था 경제 経済
gdp|produit_intérieur_brut producto_interno_bruto bruttoinlandsprodukt produto_interno_bruto prodotto_interno_lordo सकल_घरेलू_उत्पाद जीडीपी 국내총생산 国内総生産
budget|presupuesto haushaltsplan orçamento bilancio_preventivo बजट 예산 予算
tax|impôts impuesto impuestos steuern impostos tasse कराधान 세금 税金
agriculture|agricultura landwirtschaft agricoltura कृषि खेती 농업 農業
crop|cultures_agricoles cultivos nutzpflanzen culturas_agrícolas colture फसल फसलों 작물 作物
market|marché marchés mercado mercados markt märkte mercato mercati बाजार बाज़ार 시장 市場
mandi|मंडी मण्डी मंडियों
food|alimentaire alimentaires alimentos lebensmittel cibo खाद्य भोजन 식품 食品
inspection|inspección inspecciones kontrollen inspeções ispezioni निरीक्षण 검사 検査
animal|animaux animales tiere animais animali पशु जानवर 동물 動物
dog|chien chiens perro perros hunde cães cani कुत्ते 犬
cat|chat_domestique chats_domestiques gato gatos katze katzen gatti बिल्लियाँ बिल्ली 고양이 猫
bird|oiseau oiseaux pájaro pájaros vögel uccelli पक्षी 조류 鳥
book|livre livres libro libros buch bücher livro livros libri पुस्तक किताब पुस्तकें किताबें 도서 本の一覧
library|bibliothèque bibliothèques biblioteca bibliotecas bibliothek bibliotheken biblioteche पुस्तकालय 도서관 図書館
library checkouts|prêts_en_bibliothèque préstamos_bibliotecarios bibliotheksausleihen empréstimos_bibliotecários prestiti_bibliotecari 도서대출 図書貸出
art|beaux_arts artes_visuales kunst arte कला 미술 美術
museum|musée musées museo museos museen museus musei संग्रहालय 박물관 博物館
music|musique música musik musica संगीत 음악 音楽
language|langue langues idioma idiomas sprache sprachen língua línguas lingua lingue भाषा भाषाओं 언어 言語
sign language|langue_des_signes lengua_de_signos lengua_de_señas gebärdensprache língua_de_sinais lingua_dei_segni सांकेतिक_भाषा संकेत_भाषा 수어 手話
dictionary|dictionnaire diccionario wörterbuch dicionário dizionario शब्दकोश 사전 辞書
image|imagen imágenes bild bilder imagens immagine immagini चित्र तस्वीर 이미지 画像
text|texte textes texto textos testi पाठ 텍스트 テキスト
speech|voix_humaine habla spracheingabe fala parlato भाषण 음성 音声
sentiment analysis|analyse_des_sentiments análisis_de_sentimientos stimmungsanalyse análise_de_sentimentos analisi_del_sentiment 감성분석 感情分析
political|politique politiques político políticos politisch politische politici राजनीतिक 정치 政治
astronomy|astronomie astronomía astronomia खगोलशास्त्र 천문학 天文学
space station|station_spatiale estación_espacial raumstation estação_espacial stazione_spaziale अंतरिक्ष_स्टेशन 우주정거장 宇宙ステーション
international space station|station_spatiale_internationale estación_espacial_internacional internationale_raumstation estação_espacial_internacional stazione_spaziale_internazionale अंतरराष्ट्रीय_अंतरिक्ष_स्टेशन 국제우주정거장 国際宇宙ステーション
satellite|satélites satelliten satelliti उपग्रह 위성 衛星
football|fútbol futebol fußball फुटबॉल 축구 サッカー
cricket|क्रिकेट 크리켓 クリケット
holiday|jour_férié jours_fériés días_festivos festivos feiertage feriados festività छुट्टियाँ अवकाश 공휴일 祝日
weight|poids körpergewicht वजन 체중 体重
recording|enregistrements_sonores grabaciones aufnahmen gravações registrazioni रिकॉर्डिंग 녹음 録音
metadata|métadonnées metadatos metadaten metadados metadati मेटाडेटा 메타데이터 メタデータ
statistics|statistiques estadísticas statistik statistiken estatísticas statistiche आंकड़े आँकड़े सांख्यिकी 통계 統計
dataset|jeu_de_données jeux_de_données conjunto_de_datos conjuntos_de_datos datensatz datensätze conjunto_de_dados conjuntos_de_dados डेटासेट 데이터셋 データセット
data|données datos daten dados dati डेटा डाटा 자료 데이터 データ
API|एपीआई एपी_आई
without API key|sans_clé_api sans_clé_d_api sin_clave_api sin_clave_de_api ohne_api_schlüssel ohne_api_key sem_chave_api sem_chave_de_api senza_chiave_api बिना_एपीआई_कुंजी एपीआई_कुंजी_के_बिना बिना_api_कुंजी बिना_api_key api_key_के_बिना api_키_없이 api키_없이 apiキーなし apiキー不要
without key|sans_clé sin_clave ohne_schlüssel sem_chave senza_chiave बिना_कुंजी बिना_चाबी 키_없이 キー不要
without registration|sans_inscription sin_registro ohne_anmeldung sem_cadastro senza_registrazione पंजीकरण_के_बिना 회원가입_없이 登録不要
only|uniquement seulement solamente únicamente ausschließlich nur somente soltanto केवल सिर्फ केवलमात्र 오직 のみ
without|sans ohne senza बिना sin sem
free|gratuit gratuite gratuits gratuites gratis kostenlos gratuito gratuita मुफ़्त मुफ्त निःशुल्क 무료 無料
paid|payant payante de_pago kostenpflichtig शुल्क_आधारित 유료 有料 a_pagamento
real time|temps_réel tiempo_real echtzeit tempo_real tempo_reale वास्तविक_समय 실시간 リアルタイム
live|en_direct en_vivo ao_vivo in_diretta लाइव लाइव_में 생중계 ライブ
daily|quotidien quotidienne quotidiennement diario diaria diariamente täglich giornaliero giornaliera दैनिक रोजाना रोज़ाना प्रतिदिन 일별 매일 毎日 日別
weekly|hebdomadaire semanal wöchentlich settimanale साप्ताहिक 주별 매주 毎週 週別
monthly|mensuel mensuelle mensuelles mensuels par_mois mensual mensuales por_mes monatlich monatliche monatlichen mensais mensal por_mês mensile mensili मासिक हर_महीने 월별 매월 毎月 月別
quarterly|trimestriel trimestrielle trimestral vierteljährlich trimestrale तिमाही 분기별 四半期別
annual|annuel annuelle annuels annuelles annuellement anual anuales jährlich jährliche jährlichen anuais annuale annuali वार्षिक सालाना हर_साल 연간 毎年
half yearly|semestriel semestrielle semestral halbjährlich semestrale अर्धवार्षिक 반기별 半年ごと
hourly|par_heure por_hora stündlich प्रति_घंटा 시간별 毎時
historical|historique historiques histórico históricos histórica históricas historisch historische historischen storici storico storica ऐतिहासिक 과거 過去
current|actuel actuelle actuels actuelles actuales aktuell aktuelle aktuellen attuale वर्तमान मौजूदा 현재 現在
latest|dernières_données dernières_mises_à_jour últimos_datos neueste aktuellste dados_mais_recentes dati_più_recenti नवीनतम ताज़ा ताजा 최신 最新
today|aujourd_hui hoy heute hoje oggi आज आज_के आज_का 오늘 今日
year|année années año años jahr jahre jahren anno anni वर्ष साल 년 年
month|mois meses monat monate mese mesi महीना महीने 월 月
day|jour jours días dias tage giorno giorni दिन
public transport|transports_en_commun transporte_público öffentliche_verkehrsmittel trasporto_pubblico सार्वजनिक_परिवहन 대중교통 公共交通
public|publique publiques público públicos pública públicas öffentlich öffentliche pubblico pubblici सार्वजनिक 공공 公共
country code|code_pays código_de_país ländercode देश_कोड 국가코드 国コード
number|nombre_de anzahl_der numero_di की_संख्या संख्या 개수
rate|tasas दर दरें 비율
temperature|temperaturwerte
average|moyenne promedio durchschnitt durchschnittliche औसत 평균 平均
minimum|mínimo mínima mindestwert न्यूनतम 최소 最小
maximum|máximo máxima höchstwert अधिकतम 최대 最大
by year|par_année por_año por_ano nach_jahr per_anno वर्षवार 연도별 年別
by district|par_district por_distrito nach_bezirk जिलावार जिला_वार 자치구별
by state|par_état por_estado राज्यवार राज्य_वार
yearly|pro_jahr प्रति_वर्ष
regional|régionales régionale regionales क्षेत्रीय 지역별
rural|ग्रामीण 농촌 農村
urban|urbain urbaine urbano urbana शहरी 도시지역 都市部
agricultural|agricole agrícola कृषि_संबंधी 농업용
off leash|sans_laisse sin_correa ohne_leine sem_coleira senza_guinzaglio
gas station|station_service stations_service gasolineras tankstellen postos_de_gasolina stazioni_di_servizio पेट्रोल_पंप 주유소 ガソリンスタンド
cloud|nuages nubes wolken nuvens nuvole बादल 구름 雲
records|enregistrés enregistrées registrados registradas aufgezeichnete अभिलेख
find|तलाश ढूँढें खोजो पता_करें
time series|série_temporelle séries_temporelles serie_temporal series_temporales zeitreihen séries_temporais serie_storica समय_श्रृंखला 시계열 時系列
open data|données_ouvertes datos_abiertos offene_daten dados_abertos dati_aperti 열린데이터 オープンデータ
development|développement desarrollo entwicklung desenvolvimento sviluppo विकास 개발 開発
united nations|nations_unies naciones_unidas vereinte_nationen nações_unidas nazioni_unite संयुक्त_राष्ट्र 국제연합 国際連合
except|sauf excepto außer exceto tranne छोड़कर 제외 除く
without API key|sans_clé_d_accès_api sin_llave_api sin_necesidad_de_clave_api ohne_api_schluessel sem_chave_de_acesso_api बिना_एपीआई_की एपीआई_की_के_बिना api_키가_필요_없는 api_키가_필요없는 apiキーなしで
hourly|heure_par_heure cada_hora प्रति_घंटे 시간당 1時間ごと
school enrollment|scolarisation escolarización schuleinschreibung स्कूल_नामांकन
employment rate|taux_d_emploi tasa_de_empleo beschäftigungsquote 고용률 就業率
unemployment rate|taux_de_chômage tasa_de_desempleo arbeitslosenquote taxa_de_desemprego tasso_di_disoccupazione बेरोजगारी_दर 실업률 失業率
financial|financier financière financieras finanzielle financeira finanziario वित्तीय 금융 金融
foreign trade|comercio_exterior comércio_exterior außenhandel विदेश_व्यापार
trade|व्यापार 무역 貿易
tourism|tourisme turismo tourismus पर्यटन 관광 観光
seismic|sismique sísmico sísmica seismisch भूकंपीय
international|internacional internazionale 국제 国際
weather station|station_météo estaciones_meteorológicas wetterstationen estação_meteorológica stazioni_meteo मौसम_केंद्र 기상관측소 気象観測所
rainfall|précipitation pluviométrie वर्षा_की_मात्रा
account|compte_bancaire cuenta_bancaria bankkonto conta_bancária conto_bancario बैंक_खाता बैंक_खाते
well|कुआँ कुएं
bengali|bengalí bengalisch बंगाली 벵골어 ベンガル語
""".strip()

_GEO = """
India|indienne indien inde índia भारत भारतीय 인도 インド
France|francia frança frankreich फ्रांस 프랑스 フランス
Germany|allemagne alemania alemanha germania deutschland जर्मनी 독일 ドイツ
Italy|italie italia italien इटली 이탈리아 イタリア
Spain|espagne españa spanien espanha spagna स्पेन 스페인 スペイン
Brazil|brésil brasil brasilien brasile ब्राजील 브라질 ブラジル
Japan|japon japón japão giappone जापान 일본 日本
South Korea|corée_du_sud corea_del_sur südkorea coreia_do_sul corea_del_sud दक्षिण_कोरिया 대한민국 한국 韓国
China|chine cina चीन 중국 中国
United States|états_unis estados_unidos vereinigte_staaten stati_uniti संयुक्त_राज्य_अमेरिका 미국 米国 アメリカ合衆国
United Kingdom|royaume_uni reino_unido vereinigtes_königreich regno_unito यूनाइटेड_किंगडम 영국 英国
Europe|europa यूरोप 유럽 ヨーロッパ
Australia|australie australien ऑस्ट्रेलिया 호주 オーストラリア
Malaysia|malaisie malasia malásia मलेशिया 말레이시아 マレーシア
London|londres londra लंदन 런던 ロンドン
Paris|पेरिस 파리 パリ
Berlin|बर्लिन 베를린 ベルリン
Delhi|दिल्ली 델리 デリー
Mumbai|मुंबई मुम्बई 뭄바이 ムンバイ
Bengaluru|बेंगलुरु बंगलुरु
Chennai|चेन्नई
Kolkata|कोलकाता
Seoul|séoul seúl 서울 서울시 서울특별시 ソウル
Tokyo|tokio tóquio टोक्यो 도쿄 東京 東京都
New York|न्यूयॉर्क 뉴욕 ニューヨーク
""".strip()

# Retain identifiers and abbreviations. Only remove query scaffolding after a
# translated content term supplies a language cue. Ambiguous short words like
# “no”, “die”, “sin” and “am” need additional language context.
_FRAME = set(
    """
où sont quelle quelles quels trouver données cherche chercher montrez afficher comment
les le la les des de du aux au à en et à dans pour par un une près s il vous plaît s il vous plait près autour liste du
dónde cuales cuáles buscar quiero puedo encontrar datos lista sobre hay el los las una del
por para con y como cómo puedo mostrar dame muéstrame ver disponible necesito dónde
wo suche finden zeige bitte welche gibt es von der den dem das des für und im aus zum zur nach den
onde pesquisar procurar encontrar dados mostrar os as da dos das em do com e quais
dove trovare cerca mostra dei degli delle della del per il gli lo nella nel da di
मुझे दिखाएं दिखाओ बताएं बताओ खोजें में के का की से किस कहाँ कहां हैं है लिए और कैसे करें क्या बताइए बतायें कौन सा होती चाहिए पता
찾기 검색 알려줘 보여줘
""".split()
)
_KOREAN_PARTICLES = (
    "에서",
    "으로",
    "까지",
    "부터",
    "에는",
    "은",
    "는",
    "이",
    "가",
    "의",
    "을",
    "를",
    "에",
    "과",
    "와",
    "로",
)
_JAPANESE_PARTICLES = set("の で に と を が は から まで 教えて ください".split())
_HESITANT = set(
    "pays livres vent ville arte sans hoy gare sante rio marche maladie sin sem".split()
)


def _key(s):
    return ud.normalize("NFC", s.casefold())


def _latin(s):
    return "".join(c for c in ud.normalize("NFD", s) if ud.category(c) != "Mn")


def _vocab():
    vocab = {}
    for row in (_CONCEPTS + "\n" + _GEO).splitlines():
        meaning, words = row.split("|", 1)
        for form in words.split():
            source = _key(form.replace("_", " "))
            if source in vocab and vocab[source] != meaning:
                raise ValueError("Conflicting translation " + source)
            vocab[source] = meaning
    # Include omitted accents where a folded phrase has a single rendering.
    # Never strip combining marks in Hindi or other non-Latin scripts.
    plain = {}
    for source, meaning in vocab.items():
        if not source.isascii() and _latin(source).isascii():
            alt = _latin(source)
            if (
                alt not in vocab
                and alt != meaning.casefold()
                and alt
                not in {
                    "age",
                    "seul",
                    "india",
                    "sante",
                    "pays",
                    "metro",
                    "oceans",
                    "categories",
                    "temperatures",
                    "rio",
                    "río",
                    "annees",
                    "maxima",
                    "minima",
                }
            ):
                plain[alt] = meaning if plain.get(alt, meaning) == meaning else None
    vocab.update({k: v for k, v in plain.items() if v})
    return vocab


VOCAB = _vocab()
_MAX = max(len(term.split()) for term in VOCAB)
_JA = re.compile("[ぁ-ヿ一-鿿]")
_SEG = re.compile(
    "|".join(
        map(
            re.escape,
            sorted(
                [x for x in VOCAB if _JA.search(x) and " " not in x] + list(_JAPANESE_PARTICLES),
                key=lambda x: (-len(x), x),
            ),
        )
    )
)
_KO = re.compile("[가-힣]+")
_OPAQUE = re.compile(
    r"(?:https?://\S+|[\w-]+(?:[._:/][\w-]+)+|[A-Za-z]+-[0-9]+|[0-9]+(?:[.,][0-9]+)*(?:%|[a-zA-Z]+)?)(?!\w)",
    re.UNICODE,
)


def _parts(text):
    for piece in text.split():
        word = piece.strip("!?.,;:¿¡()[]{}«»“”\"'。？！।、")
        if not word:
            continue
        if _OPAQUE.fullmatch(word):
            yield word
            continue
        if _JA.search(word):
            # Longest recognized Japanese terms. Unknown text stays available.
            start = 0
            for m in _SEG.finditer(word):
                if m.start() > start:
                    yield word[start : m.start()]
                yield m[0]
                start = m.end()
            if start < len(word):
                yield word[start:]
            continue
        if _KO.fullmatch(word) and word not in VOCAB:
            for suffix in _KOREAN_PARTICLES:
                if word.endswith(suffix) and word[: -len(suffix)] in VOCAB:
                    word = word[: -len(suffix)]
                    break
        if "-" in word and _key(word.replace("-", " ")) in VOCAB:
            yield from word.split("-")
        elif re.search("[’']", word) and re.match("^[ldLD][’']", word):
            yield word[0]
            yield word[2:]
        elif _key(word.replace("’", " ").replace("'", " ")) in VOCAB:
            yield from re.split("[’']", word)
        else:
            yield word


def _lookup(terms):
    for n in range(len(terms), 0, -1):
        key = " ".join(terms[:n])
        if key in VOCAB:
            return n, key, VOCAB[key]
    return 0, None, None


def translated_terms(text: str) -> str:
    """English content words when confident. Unknown names and numbers survive."""
    if not text or len(text) > 1000:
        return text
    words = list(_parts(ud.normalize("NFC", text)))
    keys = [_key(w) for w in words]
    mapping = []
    i = 0
    while i < len(words):
        n, key, meaning = _lookup(tuple(keys[i : i + _MAX]))
        # Do not turn short identifiers such as INDE into literal words.
        if n == 1 and words[i].isascii() and words[i].isupper() and len(words[i]) <= 5:
            n = 0
        if n:
            mapping.append((key, meaning, " ".join(words[i : i + n])))
        else:
            mapping.append((keys[i], None, words[i]))
        i += max(n, 1)
    cues = sum(1 for k, v, w in mapping if v and k not in _HESITANT and v.casefold() != k)
    if not cues:
        return text
    out = []
    for i, (key, meaning, original) in enumerate(mapping):
        if meaning:
            out.append(meaning)
        elif key in _JAPANESE_PARTICLES:
            continue
        elif key in _FRAME or key in ("l", "d"):
            if (original.isupper() and original.isascii()) or (
                i
                and i + 1 < len(mapping)
                and mapping[i - 1][1] is None
                and mapping[i + 1][1] is None
                and mapping[i - 1][2].istitle()
                and mapping[i + 1][2].istitle()
            ):
                out.append(original)
        else:
            out.append(original)
    return " ".join(out) if out else text
