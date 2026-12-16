from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('', views.home, name='index'),
    path('montagem/', views.montagem, name='montagem'),
    path('montagem/adicionar/<int:pk>/', views.selecionar_peca, name='selecionar_peca'),
    path('montagem/remover/<int:pk>/', views.remover_peca, name='remover_peca'),
    path('cadastro/', views.cadastro, name='cadastro'),
    path('login/', views.LoginComEmailView.as_view(), name='login'),
    path('logout/', views.SairView.as_view(), name='logout'),
    path('perfil/', views.perfil, name='perfil'),
    path('perfil/editar/', views.editar_perfil, name='editar_perfil'),
    path('perfil/senha/', views.alterar_senha, name='alterar_senha'),
    path('perfil/setups/<int:pk>/', views.detalhe_setup, name='detalhe_setup'),
    path('perfil/setups/<int:pk>/editar/', views.editar_setup, name='editar_setup'),
    path('perfil/setups/<int:pk>/excluir/', views.excluir_setup, name='excluir_setup'),
    path('gerenciar/', views.listar_catalogo, name='gerenciar'),
    path('gerenciar/<str:secao>/', views.listar_catalogo, name='catalogo_lista'),
    path('gerenciar/<str:secao>/novo/', views.formulario_catalogo, name='catalogo_criar'),
    path('gerenciar/<str:secao>/<int:pk>/', views.detalhe_catalogo, name='catalogo_detalhe'),
    path('gerenciar/<str:secao>/<int:pk>/editar/', views.formulario_catalogo, name='catalogo_editar'),
    path('gerenciar/<str:secao>/<int:pk>/excluir/', views.excluir_catalogo, name='catalogo_excluir'),
]