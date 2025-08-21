from django.contrib import admin
from .models import Product, Category, CartItem, Order, OrderItem, Payment, TeamMember
from django.utils.html import format_html

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product', 'quantity', 'price', 'subtotal')
    
    def subtotal(self, instance):
        return instance.price * instance.quantity
    subtotal.short_description = 'Subtotal'

class OrderAdmin(admin.ModelAdmin):
    # CHANGED: Added list_editable for status
    list_display = ('id', 'user', 'created_at', 'total_price', 'status', 'display_items')
    list_editable = ('status',)  # Makes status editable in list view
    list_filter = ('status', 'created_at')
    search_fields = ('user__username', 'id')
    inlines = [OrderItemInline]
    
    # CHANGED: Simplified readonly_fields (status will remain editable)
    readonly_fields = ('created_at', 'total_price', 'display_items', 'user')
    
    # CHANGED: Added actions for bulk status changes
    actions = ['mark_as_completed', 'mark_as_pending', 'mark_as_failed']
    
    fieldsets = (
        (None, {
            'fields': ('user', 'status', 'created_at', 'total_price')
        }),
        ('Payment Info', {
            'fields': ('payment',),
            'classes': ('collapse',)
        }),
    )

    def display_items(self, obj):
        items = obj.items.all().select_related('product')  # Optimize DB queries
        item_list = []
        for item in items:
            item_list.append(
                f"{item.product.name} "
                f"(₹{item.price:.2f} × {item.quantity} = ₹{item.price * item.quantity:.2f})"
            )
        return format_html("<br>".join(item_list))  # Show each item on new line

    display_items.short_description = "Order Items (Price × Qty = Total)"

    # NEW: Action methods for bulk status updates
    @admin.action(description="Mark selected as Completed")
    def mark_as_completed(self, request, queryset):
        queryset.update(status='C')
        
    @admin.action(description="Mark selected as Pending")
    def mark_as_pending(self, request, queryset):
        queryset.update(status='P')
        
    @admin.action(description="Mark selected as Failed")
    def mark_as_failed(self, request, queryset):
        queryset.update(status='F')

admin.site.register(Product)
admin.site.register(Category)
admin.site.register(CartItem)
admin.site.register(Order, OrderAdmin)
admin.site.register(OrderItem)
admin.site.register(Payment)
admin.site.register(TeamMember)