from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    """Pour les dictionnaires"""
    return dictionary.get(key)

@register.filter
def get_list_item(lst, index):
    """Pour les listes - récupère un élément par index"""
    try:
        return lst[index]
    except (IndexError, TypeError):
        return None