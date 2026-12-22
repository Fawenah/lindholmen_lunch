# scrapers/kooperativet.py

from bs4 import BeautifulSoup
from copy import copy
import re
import requests
from typing import Dict, Optional
from scrapers.base import LunchScraper, DailyMenu, MenuItem

class KooperativetScraper(LunchScraper):
    URL = "https://www.kooperativet.se/"
    _PRICE = "130 kr"

    def __init__(self):
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            )
        }
        response = requests.get(self.URL, headers=headers)
        response.raise_for_status()
        self.soup = BeautifulSoup(response.text, "html.parser")
        self._menus: Dict[str, DailyMenu] = {}
        self.fetch()

    def fetch(self) -> None:
        self._menus = {}
        weekdays = {
            "monday": "måndag", "tuesday": "tisdag", "wednesday": "onsdag",
            "thursday": "torsdag", "friday": "fredag",
        }
        # Accordion panels include the complete menu even while collapsed.
        panels = {}
        for panel in self.soup.select("[data-day]"):
            label = panel.select_one(".day-name")
            if label:
                panels[label.get_text(strip=True).lower()] = panel

        for day, swedish_day in weekdays.items():
            panel = panels.get(swedish_day)
            if panel is not None:
                items = []
                for group in panel.select(".dish-group"):
                    heading = group.select_one(".dish-cat")
                    category = heading.get_text(strip=True) if heading else None
                    for paragraph in group.select(".dish-rt p"):
                        item = self._parse_item(paragraph.get_text(" ", strip=True), category)
                        if item:
                            items.append(item)
                if items:
                    self._menus[day] = DailyMenu(day=day, items=items)
                continue

            section = self.soup.find("div", {"id": day})
            if not section:
                # Some menus no longer have a weekday ID. Both menu columns
                # share a container_wrap ancestor with the lunch heading.
                heading = self.soup.find(
                    re.compile(r"^h[1-6]$"),
                    string=re.compile(rf"^\s*Lunch\s+{swedish_day}\b", re.I),
                )
                if heading:
                    section = heading.find_parent("div", class_="container_wrap")
            if not section:
                continue

            paragraphs = section.find_all("p")
            current_category = None
            items = []

            for p in paragraphs:
                # Removing category labels must not mutate the cached page.
                p = copy(p)
                # Detect and extract <strong> category tags
                strong = p.find("strong")
                if strong:
                    current_category = strong.get_text(strip=True).strip(" :")
                    strong.extract()

                item = self._parse_item(p.get_text(" ", strip=True), current_category)
                if item:
                    items.append(item)

            if items:
                self._menus[day] = DailyMenu(day=day, items=items)

    def _parse_item(self, text: str, category: Optional[str]) -> Optional[MenuItem]:
        text = re.sub(r"[\u200b-\u200d\ufeff]", "", text).strip()
        if not text:
            return None
        for separator in ("-", "–"):
            if separator in text:
                name, description = map(str.strip, text.split(separator, 1))
                return MenuItem(name=name, description=description, price=self._PRICE, category=category)
        return MenuItem(name=text, price=self._PRICE, category=category)

    def get_menu_for_day(self, day: str) -> Optional[DailyMenu]:
        return self._menus.get(day.lower())

    def get_all_menus(self) -> Dict[str, DailyMenu]:
        return self._menus
