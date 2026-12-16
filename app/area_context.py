"""Sourced context for the area panel on the needs board.

Every fact names its source and year. Nothing here comes from the people who
posted needs or from AidBridge's own data. Keys are the province names used on
the map (ASCII spelling)."""


def _p(text, source, year, url):
    return {"text": text, "source": source, "year": year, "url": url}


_WB = _p("The February 2023 earthquakes caused widespread damage across 11 provinces, home to about 14 million people, 16.5 percent of T\u00fcrkiye's population.",
         "World Bank, GRADE report", 2023,
         "https://documents1.worldbank.org/curated/en/099022723021250141/pdf/P1788430aeb62f08009b2302bd4074030fb.pdf")
_BLD = _p("Across the affected region, assessments counted 35,355 destroyed buildings, 17,491 needing urgent demolition and 179,786 heavily damaged.",
          "Bulletin of Earthquake Engineering", 2024,
          "https://link.springer.com/article/10.1007/s10518-024-01865-5")
_HEALTH = _p("Since 1 January 2026, Syrians under temporary protection can be asked to pay health contribution fees, which UNHCR says raises costs for low-income households.",
             "UNHCR, Annual Results Report", 2025,
             "https://www.unhcr.org/sites/default/files/2026-06/unhcr-annual-results-report-2025-turkiye.pdf")
_RANK = "https://www.bursahakimiyet.com.tr/bursa/bursa-da-yasayan-suriyeli-sayisi-aciklandi-dikkat-ceken-tablo-erzurum-mus-samsun-artvin-1574819"

EARTHQUAKE_PROVINCES = (
    "Adana", "Adiyaman", "Diyarbakir", "Elazig", "Gaziantep", "Hatay",
    "Kahramanmaras", "Kilis", "Malatya", "Osmaniye", "Sanliurfa",
)

PROFILES = {
    "Hatay": {
        "headline": "Hatay is one of the worst-hit provinces of the February 2023 earthquakes. Rebuilding is under way, but many people are still displaced.",
        "points": [
            _p("The governor said that 40 percent of the province's buildings had become unusable, with more than 88,400 buildings demolished.",
               "Bianet, citing the Hatay governor", 2025,
               "https://bianet.org/haber/the-never-ending-temporary-life-in-a-hatay-tent-city-304320"),
            _p("A report by the Hatay Earthquake Victims' Association said more than 400,000 people were still living in container-home cities.",
               "Khaleej Times (AFP)", 2025,
               "https://www.khaleejtimes.com/world/mena/two-years-after-quake-disaster-turkeys-painful-recovery-continues?amp=1"),
            _p("The government says 153,755 homes and workplaces had been handed over in Hatay by 27 December 2025.",
               "Anadolu Agency", 2025,
               "https://www.aa.com.tr/en/turkiye/turkish-president-hails-largest-reconstruction-mobilization-as-455-000th-disaster-home-delivered/3782673"),
            _p("A June 2026 analysis found that displacement in Antakya has not ended and is continuing in changed forms.",
               "IPC-Mercator, Sabanc\u0131 University", 2026,
               "https://ipc.sabanciuniv.edu/Content/Images/CKeditorImages/20260617-15064456.pdf"),
            _p("Applications for unemployment benefit rose by 83 percent in Hatay between January and November 2023.",
               "Bianet, citing \u0130\u015eKUR data", 2024,
               "https://bianet.org/haber/report-2023-earthquakes-cost-turkey-150-billion-dollars-291549"),
        ],
    },
    "Konya": {
        "headline": "Konya is a major farming basin, known as T\u00fcrkiye's breadbasket, and water is its main pressure.",
        "points": [
            _p("2025 was one of the harshest droughts in T\u00fcrkiye in half a century. About 70 percent of the country's land was in severe or worse drought by August 2025.",
               "Daily Sabah", 2025,
               "https://www.dailysabah.com/turkiye/2025-brought-turkiye-its-harshest-drought-in-50-years-expert-says/news/amp"),
            _p("Close to 700 sinkholes had been counted in the Konya basin by late 2025. Experts link them to drought and heavy groundwater pumping for irrigation.",
               "AccuWeather", 2025,
               "https://www.aol.com/articles/nearly-700-massive-sinkholes-consume-192307658.html"),
            _p("Farmers describe having to drill deeper wells every year to reach water.",
               "Bianet", 2025,
               "https://bianet.org/haber/konya-sinkholes-the-harbinger-of-a-food-crisis-302884"),
            _p("Konya hosts over 114,000 Syrians under temporary protection.",
               "UNHCR operational update", 2025,
               "https://data.unhcr.org/en/documents/download/116483"),
        ],
    },
    "Adana": {
        "headline": "Adana was damaged in the February 2023 earthquakes and is one of T\u00fcrkiye's largest hosts of Syrian refugees.",
        "points": [
            _WB,
            _BLD,
            _p("By official migration figures reported in January 2025, Adana ranked fifth among provinces by number of Syrians under temporary protection.",
               "Bursa Hakimiyet, reporting official figures", 2025, _RANK),
            _HEALTH,
        ],
    },
    "Bursa": {
        "headline": "Bursa is one of T\u00fcrkiye's larger hosts of Syrian refugees, though the number is falling.",
        "points": [
            _p("Syrians under temporary protection in Bursa fell from 167,859 in January 2025 to about 138,000 on 5 February 2026. Bursa ranked seventh nationally.",
               "Bursa Hakimiyet, reporting official figures", 2026, _RANK),
            _p("UNHCR lists Bursa among the five provinces of the Marmara region with the most refugees, with Istanbul, Kocaeli, Sakarya and Tekirdag.",
               "UNHCR operational update", 2025,
               "https://data.unhcr.org/en/documents/download/120896"),
            _HEALTH,
        ],
    },
}


def profile_for(name):
    """The sourced profile for a province, or None when we have nothing we can source."""
    if name in PROFILES:
        return PROFILES[name]
    if name in EARTHQUAKE_PROVINCES:
        return {
            "headline": f"{name} is one of the 11 provinces damaged by the February 2023 earthquakes.",
            "points": [_WB, _BLD],
        }
    return None