from django.db import models


class AuditLog(models.Model):
    user = models.ForeignKey('users.User', on_delete=models.CASCADE, verbose_name='操作人')
    model_name = models.CharField('模型名称', max_length=100)
    object_id = models.IntegerField('对象ID')
    action = models.CharField('操作', max_length=50)
    description = models.TextField('描述', blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        app_label = 'audit'
        verbose_name = '审计日志'
        verbose_name_plural = verbose_name

    @classmethod
    def log(cls, user, model_name, object_id, action, description=''):
        cls.objects.create(
            user=user,
            model_name=model_name,
            object_id=object_id,
            action=action,
            description=description
        )
