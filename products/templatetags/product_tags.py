from django import template

register = template.Library()

@register.filter
def get_verbose_name(model_class):
    return model_class._meta.verbose_name_plural.title() 