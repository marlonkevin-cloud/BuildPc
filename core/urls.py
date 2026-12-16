from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('', views.home, name='index'),
    path('montagem/', views.montagem, name='montagem'),
    path('cadastro/', views.cadastro, name='cadastro'),
    path('login/', views.LoginComEmailView.as_view(), name='login'),
    path('logout/', views.SairView.as_view(), name='logout'),
    path('perfil/', views.perfil, name='perfil'),
    path('perfil/editar/', views.editar_perfil, name='editar_perfil'),
    path('perfil/senha/', views.alterar_senha, name='alterar_senha'),
]