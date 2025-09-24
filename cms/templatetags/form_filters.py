from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    """
    Template filter to get an item from a dictionary using bracket notation
    This allows accessing dictionary items with keys containing hyphens
    """
    return dictionary.get(key) 


@register.filter
def field_for_step(field, step):
    """Returns the field only if it belongs to the specified step"""
    return field if field.field.widget.attrs.get('data_step') == step else None

@register.filter(name='addclass')
def addclass(field, css):
    return field.as_widget(attrs={'class': css})