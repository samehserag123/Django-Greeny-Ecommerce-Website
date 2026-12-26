from .themes import THEMES, current_theme, store_details


def get_company(request):
    company, theme = store_details(request), current_theme()
    other = next((item for item in THEMES if item[0] != theme), None)
    can_switch = company is None or company.allow_theme_switch
    return {'company': company, 'theme': theme, 'other_theme': other if can_switch else None}
