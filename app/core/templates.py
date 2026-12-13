from fastapi.templating import Jinja2Templates
from plotly.offline import get_plotlyjs_version

from app.core.config import BASE_DIR, settings
from app.views.flash import pop_flashes
from app.views.formatting import (
    amount_class,
    date_ru,
    money,
    month_label,
    percent_of,
    signed_amount,
)
from app.views.navigation import NAV_ITEMS, is_active

templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))

templates.env.globals.update(
    settings=settings,
    nav_items=NAV_ITEMS,
    is_active=is_active,
    get_flashes=pop_flashes,
    signed_amount=signed_amount,
    percent_of=percent_of,
    plotly_js_url=f"https://cdn.plot.ly/plotly-{get_plotlyjs_version()}.min.js",
)

templates.env.filters.update(
    money=money,
    amount_class=amount_class,
    month_label=month_label,
    date_ru=date_ru,
)
