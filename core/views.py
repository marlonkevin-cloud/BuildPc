from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.models import User
from django.contrib.auth.views import LoginView, LogoutView
from django.db import IntegrityError, transaction
from django.db.models import Prefetch
from django.shortcuts import redirect, render

from .forms import CadastroUsuarioForm, LoginEmailForm, PerfilForm
from .models import Categoria, Peca, Perfil


def home(request):
    return render(request, 'core/index.html')


def filtrar_pecas(request, pecas):
    busca = request.GET.get('busca', '').strip()
    categoria_id = request.GET.get('categoria', '')
    categorias = Categoria.objects.order_by('nome')
    categoria_selecionada = next(
        (categoria.pk for categoria in categorias if str(categoria.pk) == categoria_id), None
    )

    if busca:
        pecas = pecas.filter(nome__icontains=busca)
    if categoria_selecionada is not None:
        pecas = pecas.filter(categoria_id=categoria_selecionada)

    return pecas, {
        'busca': busca,
        'categoria_selecionada': categoria_selecionada,
        'categorias_filtro': categorias,
    }


def montagem(request):
    if request.method == 'POST':
        messages.info(request, 'O salvamento de setups está em desenvolvimento.')
        return redirect('core:perfil')

    pecas_ativas = Peca.objects.filter(ativo=True).select_related('marca').order_by('nome')
    pecas_exibidas, filtros = filtrar_pecas(request, pecas_ativas)
    categorias = Categoria.objects.order_by('id')
    if filtros['categoria_selecionada'] is not None:
        categorias = categorias.filter(pk=filtros['categoria_selecionada'])
    categorias = list(categorias.prefetch_related(
        Prefetch('pecas', queryset=pecas_exibidas, to_attr='pecas_ativas')
    ))
    aba = request.GET.get('aba')
    categoria_aberta = next((c.pk for c in categorias if str(c.pk) == aba), None)
    if categoria_aberta is None and categorias:
        inicial = categorias[0]
        if filtros['busca']:
            inicial = next((c for c in categorias if c.pecas_ativas), inicial)
        categoria_aberta = inicial.pk
    return render(request, 'core/montagem.html', {
        'categorias': categorias, 'categoria_aberta': categoria_aberta, **filtros,
    })


def cadastro(request):
    if request.user.is_authenticated:
        return redirect('core:perfil')

    form = CadastroUsuarioForm(request.POST if request.method == 'POST' else None)
    if form.is_valid():
        try:
            with transaction.atomic():
                usuario = form.save()
                Perfil.objects.create(usuario=usuario, telefone=form.cleaned_data['telefone'])
        except IntegrityError:
            if not User.objects.filter(email__iexact=form.cleaned_data['email']).exists():
                raise
            form.add_error('email', 'Já existe uma conta com este e-mail.')
        else:
            messages.success(request, 'Conta criada com sucesso. Entre com seu e-mail e senha.')
            return redirect('core:login')

    return render(request, 'core/cadastro.html', {'form': form})


class LoginComEmailView(LoginView):
    template_name = 'core/login.html'
    authentication_form = LoginEmailForm
    redirect_authenticated_user = True

    def get_success_url(self):
        destino = super().get_success_url()
        if destino == self.request.path:
            return self.get_default_redirect_url()
        return destino

    def form_valid(self, form):
        resposta = super().form_valid(form)
        messages.success(self.request, 'Você entrou na sua conta.')
        return resposta


class SairView(LogoutView):
    redirect_field_name = None

    def post(self, request, *args, **kwargs):
        resposta = super().post(request, *args, **kwargs)
        messages.success(request, 'Você saiu da sua conta.')
        return resposta


@login_required
def perfil(request):
    pecas = Peca.objects.select_related('categoria', 'marca')
    setups = request.user.setups.order_by('-data_criacao').prefetch_related(
        Prefetch('pecas', queryset=pecas)
    )
    return render(request, 'core/perfil.html', {'setups': setups})


@login_required
def editar_perfil(request):
    usuario = request.user
    form = PerfilForm(
        request.POST if request.method == 'POST' else None,
        instance=getattr(usuario, 'perfil', None),
        initial={'nome_completo': usuario.get_full_name()}
    )
    if form.is_valid():
        with transaction.atomic():
            usuario.first_name = form.cleaned_data['nome_completo']
            usuario.last_name = ''
            usuario.save(update_fields=['first_name', 'last_name'])
            Perfil.objects.update_or_create(
                usuario=usuario, defaults={'telefone': form.cleaned_data['telefone']}
            )
        messages.success(request, 'Dados do perfil atualizados.')
        return redirect('core:perfil')

    return render(request, 'core/editar_perfil.html', {'form': form})


@login_required
def alterar_senha(request):
    form = PasswordChangeForm(request.user, data=request.POST if request.method == 'POST' else None)
    if form.is_valid():
        usuario = form.save()
        update_session_auth_hash(request, usuario)
        messages.success(request, 'Senha alterada com sucesso.')
        return redirect('core:perfil')

    return render(request, 'core/alterar_senha.html', {'form': form})
