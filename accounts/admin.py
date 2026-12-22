from django.contrib import admin

from .models import Address, Profile, WishlistItem

admin.site.register(Profile)
admin.site.register(Address)
admin.site.register(WishlistItem)
