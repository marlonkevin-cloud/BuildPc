from django.db import migrations


def configurar_grupos(apps, schema_editor):
    banco = schema_editor.connection.alias
    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')
    User = apps.get_model('auth', 'User')
    ContentType = apps.get_model('contenttypes', 'ContentType')

    usuarios, _ = Group.objects.using(banco).get_or_create(name='Usuários')
    administradores, _ = Group.objects.using(banco).get_or_create(name='Administradores do catálogo')

    permissoes = []
    for modelo in ('peca', 'categoria', 'marca'):
        tipo, _ = ContentType.objects.using(banco).get_or_create(app_label='core', model=modelo)
        for acao in ('view', 'add', 'change', 'delete'):
            permissao, _ = Permission.objects.using(banco).get_or_create(
                content_type=tipo,
                codename=f'{acao}_{modelo}',
                defaults={'name': f'Can {acao} {modelo}'},
            )
            permissoes.append(permissao)
    administradores.permissions.add(*permissoes)

    for usuario in User.objects.using(banco).filter(is_staff=False, is_superuser=False).iterator():
        usuario.groups.add(usuarios)


class Migration(migrations.Migration):
    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
        ('core', '0002_marca_e_peca_ativa'),
    ]

    operations = [migrations.RunPython(configurar_grupos, migrations.RunPython.noop)]
