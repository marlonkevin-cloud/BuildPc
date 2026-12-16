import django.db.models.deletion
from django.db import migrations, models


def relacionar_marcas(apps, schema_editor):
    Marca = apps.get_model('core', 'Marca')
    Peca = apps.get_model('core', 'Peca')
    banco = schema_editor.connection.alias

    for peca in Peca.objects.using(banco).all():
        marca, _ = Marca.objects.using(banco).get_or_create(nome=peca.marca_texto)
        peca.marca = marca
        peca.save(using=banco, update_fields=['marca'])


def restaurar_marcas_em_texto(apps, schema_editor):
    Peca = apps.get_model('core', 'Peca')
    banco = schema_editor.connection.alias

    for peca in Peca.objects.using(banco).select_related('marca'):
        peca.marca_texto = peca.marca.nome
        peca.save(using=banco, update_fields=['marca_texto'])


class Migration(migrations.Migration):
    dependencies = [
        ('core', '0001_initial'),
    ]

    operations = [
        migrations.CreateModel(
            name='Marca',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('nome', models.CharField(max_length=100, unique=True)),
            ],
        ),
        migrations.RenameField('peca', 'marca', 'marca_texto'),
        migrations.AlterField('peca', 'marca_texto', models.CharField(max_length=100, default='')),
        migrations.AddField(
            model_name='peca',
            name='marca',
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='pecas',
                to='core.marca',
            ),
        ),
        migrations.RunPython(relacionar_marcas, restaurar_marcas_em_texto),
        migrations.RemoveField('peca', 'marca_texto'),
        migrations.AlterField(
            model_name='peca',
            name='marca',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='pecas',
                to='core.marca',
            ),
        ),
        migrations.AddField('peca', 'ativo', models.BooleanField(default=True)),
    ]
