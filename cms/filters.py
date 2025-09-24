import django_filters
from django import forms
from django.db.models import Q
from django.contrib.postgres.search import SearchVector, SearchQuery, SearchRank

from products.models import Product, ProductBrand, ProductCategory
from ratings.models import ProductReview
from core.models import Region


# Utility functions to generate choices


SORT_CHOICES = [
    ('price-high-to-low', 'Price: High to Low'),
    ('price-low-to-high', 'Price: Low to High'),
    ('a-to-z', 'Name: A to Z'),
    ('z-to-a', 'Name: Z to A'),
]


class ProductFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method='custom_search', label="Search", widget=forms.TextInput(attrs={'placeholder': 'Search'}))
    categories = django_filters.ModelChoiceFilter(method='filter_by_category_slug', label='Categories', queryset=ProductCategory.active_objects.all())
    brand = django_filters.ModelChoiceFilter(method='filter_by_brand_slug', label='Brand', queryset=ProductBrand.active_objects.all())
    sort = django_filters.ChoiceFilter(method='filter_by_sort', label='Sort', choices=SORT_CHOICES)

    class Meta:
        model = Product
        fields = [
            'q',
            'brand', 
            'sort', 
            'categories'
        ]

    def custom_search(self, queryset, name, value):
        return queryset.filter(
            Q(sku__icontains=value) | 
            Q(ean_number__icontains=value) | 
            Q(slug__icontains=value) | 
            Q(pk__icontains=value)
        )

    def filter_by_category_slug(self, queryset, name, value):
        if value:
            return queryset.filter(categories=value)
        return queryset

    def filter_by_brand_slug(self, queryset, name, value):
        if value:
            return queryset.filter(brand=value)
        return queryset

    def filter_by_sort(self, queryset, name, value):
        if value == 'price-high-to-low':
            return queryset.order_by("-price")
        elif value == 'price-low-to-high':
            return queryset.order_by("price")
        elif value == "a-to-z":
            return queryset.order_by("name")
        elif value == "z-to-a":
            return queryset.order_by("-name")
        return queryset
    

class ProductCategoryFilter(django_filters.FilterSet):
    LEVEL_CHOICES = [
        ('level_1', 'Level 1'),
        ('level_2', 'Level 2'),
        ('level_3', 'Level 3'),
        ('level_4', 'Level 4'),
        ('level_5', 'Level 5'),
    ]
    search = django_filters.CharFilter(method='custom_search', label='Search', widget=forms.TextInput(attrs={'placeholder': 'Search'}))
    level = django_filters.ChoiceFilter(method='filter_by_level', label='Level', choices=LEVEL_CHOICES)
    class Meta:
        model = ProductCategory
        fields = ['search', 'enable_in_side_menu', 'is_featured', 'level',]
    
    def custom_search(self, queryset, name, value):
        return queryset.filter(
            Q(name__icontains=value) |
            Q(slug__icontains=value)
        )
    
    def filter_by_level(self, queryset, name, value):
        if value == 'level_1':
            return queryset.filter(level=1)
        elif value == 'level_2':
            return queryset.filter(level=2)
        elif value == 'level_3':
            return queryset.filter(level=3)
        elif value == 'level_4':
            return queryset.filter(level=4)
        elif value == 'level_5':
            return queryset.filter(level=5)
        return queryset


class ProductReviewFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method='custom_search', label='Search', widget=forms.TextInput(attrs={'placeholder': 'Search'}))
    rating = django_filters.ChoiceFilter(label='Rating', choices=[(i, i) for i in range(1, 6)])
    class Meta:
        model = ProductReview
        fields = ['q', 'rating', 'is_approved']

    def custom_search(self, queryset, name, value):
        return queryset.filter(
            Q(product__name__icontains=value) |
            Q(title__icontains=value) |
            Q(review__icontains=value)
        )
    

class ProductBrandFilter(django_filters.FilterSet):
    search = django_filters.CharFilter(method='custom_search', label='Search', widget=forms.TextInput(attrs={'placeholder': 'Search'}))
    class Meta:
        model = ProductBrand
        fields = ['search', 'is_featured']
    
    def custom_search(self, queryset, name, value):
        return queryset.filter(
            Q(name__icontains=value)
        )


class RegionFilter(django_filters.FilterSet):
    search = django_filters.CharFilter(method='custom_search', label='Search', widget=forms.TextInput(attrs={'placeholder': 'Search'}))
    class Meta:
        model = Region
        fields = ['search', 'country']
        
    def custom_search(self, queryset, name, value):
        return queryset.filter(
            Q(name__icontains=value)
        )
        

