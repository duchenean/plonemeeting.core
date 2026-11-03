# -*- coding: utf-8 -*-

from bs4 import BeautifulSoup
from plone.outputfilters.filters.resolveuid_and_caption import ResolveUIDAndCaptionFilter


class PMResolveUIDAndCaptionFilter(ResolveUIDAndCaptionFilter):
    """Resolve the UID links and captions, then load the images lazily."""

    def __call__(self, data):
        data = super(PMResolveUIDAndCaptionFilter, self).__call__(data)
        if '<img' not in data:
            return data
        soup = BeautifulSoup(data, "html.parser")
        for img in soup.find_all("img"):
            # keep a "loading" value that is already set
            if "loading" not in img.attrs:
                img["loading"] = "lazy"
        return str(soup)
