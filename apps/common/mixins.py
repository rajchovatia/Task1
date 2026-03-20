class TenantQuerysetMixin:
    def get_tenant_queryset(self, model_class=None):
        model = model_class or self.model
        return model.objects.filter(tenant=self.request.user.tenant)




