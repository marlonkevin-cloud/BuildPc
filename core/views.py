from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.models import Group, User
from django.contrib.auth.views import LoginView, LogoutView
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Prefetch
from django.db.models.deletion import ProtectedError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import (
    CadastroUsuarioForm, CategoriaForm, LoginEmailForm, MarcaForm,
    NomeSetupForm, PecaForm, PerfilForm, SetupForm,
)
from .models import Categoria, Marca, Peca, Perfil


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
    if request.method == 'POST' and not request.user.is_authenticated:
        return redirect(reverse('core:login', query={'next': request.get_full_path()}))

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

    selecao = request.session.get('montagem_pecas', {})
    itens_da_sessao = pecas_ativas.filter(pk__in=selecao.values()).select_related('categoria')
    pecas_selecionadas = [
        peca for peca in itens_da_sessao.order_by('categoria_id')
        if selecao.get(str(peca.categoria_id)) == peca.pk
    ]
    selecionadas_por_categoria = {peca.categoria_id: peca for peca in pecas_selecionadas}
    for categoria in categorias:
        categoria.peca_selecionada = selecionadas_por_categoria.get(categoria.pk)

    selecao_atual = {str(peca.categoria_id): peca.pk for peca in pecas_selecionadas}
    if selecao_atual != selecao:
        request.session['montagem_pecas'] = selecao_atual

    form = NomeSetupForm(request.POST if request.method == 'POST' else None)
    if request.method == 'POST':
        if selecao_atual != selecao:
            form.add_error(None, 'Algumas peças mudaram no catálogo. Confira a montagem antes de salvar.')
        elif not pecas_selecionadas:
            form.add_error(None, 'Adicione pelo menos uma peça antes de salvar o setup.')
        if form.is_valid():
            with transaction.atomic():
                setup = form.save(commit=False)
                setup.usuario = request.user
                setup.save()
                setup.pecas.set(pecas_selecionadas)
            request.session.pop('montagem_pecas', None)
            messages.success(request, 'Setup salvo no seu perfil.')
            return redirect('core:detalhe_setup', pk=setup.pk)

    total = sum((peca.preco for peca in pecas_selecionadas), Decimal('0.00'))
    return render(request, 'core/montagem.html', {
        'categorias': categorias,
        'categoria_aberta': categoria_aberta,
        'pecas_selecionadas': pecas_selecionadas,
        'total': total,
        'form': form,
        **filtros,
    })


def voltar_para_montagem(request, aba=None, fragmento=None):
    filtros = {}
    for campo in ('busca', 'categoria'):
        valor = request.POST.get(campo)
        if valor:
            filtros[campo] = valor
    if aba is not None:
        filtros['aba'] = aba
    return redirect(reverse('core:montagem', query=filtros, fragment=fragmento))


@require_POST
def selecionar_peca(request, pk):
    peca = Peca.objects.filter(pk=pk, ativo=True).first()
    if peca is None:
        messages.error(request, 'Esta peça não está disponível para montagem.')
        return voltar_para_montagem(request)

    selecao = request.session.get('montagem_pecas', {})
    selecao[str(peca.categoria_id)] = peca.pk
    request.session['montagem_pecas'] = selecao
    return voltar_para_montagem(request, aba=peca.categoria_id)


@require_POST
def remover_peca(request, pk):
    selecao = request.session.get('montagem_pecas', {})
    for categoria, peca_id in selecao.items():
        if peca_id == pk:
            request.session['montagem_pecas'] = {
                chave: valor for chave, valor in selecao.items() if chave != categoria
            }
            return voltar_para_montagem(request, aba=categoria, fragmento='resumo')
    return voltar_para_montagem(request)


def cadastro(request):
    if request.user.is_authenticated:
        return redirect('core:perfil')

    form = CadastroUsuarioForm(request.POST if request.method == 'POST' else None)
    if form.is_valid():
        try:
            with transaction.atomic():
                usuario = form.save()
                Perfil.objects.create(usuario=usuario, telefone=form.cleaned_data['telefone'])
                grupo, _ = Group.objects.get_or_create(name='Usuários')
                usuario.groups.add(grupo)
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
def detalhe_setup(request, pk):
    setup = get_object_or_404(request.user.setups, pk=pk)
    pecas = list(setup.pecas.select_related('categoria', 'marca').order_by('categoria__nome', 'nome'))
    total = sum((peca.preco for peca in pecas), Decimal('0.00'))
    return render(request, 'core/setup_detalhe.html', {'setup': setup, 'pecas': pecas, 'total': total})


@login_required
def editar_setup(request, pk):
    setup = get_object_or_404(request.user.setups, pk=pk)
    form = SetupForm(request.POST if request.method == 'POST' else None, instance=setup)
    if form.is_valid():
        with transaction.atomic():
            form.save()
        messages.success(request, 'Setup atualizado.')
        return redirect('core:detalhe_setup', pk=setup.pk)

    return render(request, 'core/setup_editar.html', {'setup': setup, 'form': form})


@login_required
def excluir_setup(request, pk):
    setup = get_object_or_404(request.user.setups, pk=pk)
    if request.method == 'POST':
        setup.delete()
        messages.success(request, 'Setup excluído.')
        return redirect('core:perfil')

    return render(request, 'core/setup_excluir.html', {'setup': setup})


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


SECOES = {
    'pecas': {'titulo': 'Peças', 'singular': 'peça', 'modelo': Peca, 'form': PecaForm},
    'categorias': {'titulo': 'Categorias', 'singular': 'categoria', 'modelo': Categoria, 'form': CategoriaForm},
    'marcas': {'titulo': 'Marcas', 'singular': 'marca', 'modelo': Marca, 'form': MarcaForm},
}


def usuario_da_equipe(usuario):
    if usuario.is_staff:
        return True
    raise PermissionDenied


def obter_secao(secao):
    if secao not in SECOES:
        raise Http404
    return SECOES[secao]


def tem_permissao(usuario, grupo, acao):
    modelo = grupo['modelo']._meta.model_name
    return usuario.has_perm(f'core.{acao}_{modelo}')


def exigir_permissao(usuario, grupo, acao):
    if not tem_permissao(usuario, grupo, acao):
        raise PermissionDenied


def voltar_ao_catalogo(usuario, secao, grupo, pk=None):
    if not tem_permissao(usuario, grupo, 'view'):
        return redirect('core:perfil')
    if pk is None:
        return redirect('core:catalogo_lista', secao=secao)
    return redirect('core:catalogo_detalhe', secao=secao, pk=pk)


@login_required
@user_passes_test(usuario_da_equipe)
def listar_catalogo(request, secao=None):
    visiveis = {
        chave: grupo for chave, grupo in SECOES.items()
        if tem_permissao(request.user, grupo, 'view')
    }
    if not visiveis:
        raise PermissionDenied
    if secao is None:
        secao = next(iter(visiveis))
    grupo = obter_secao(secao)
    exigir_permissao(request.user, grupo, 'view')
    itens = grupo['modelo'].objects.order_by('nome', 'pk')
    filtros = {}
    if secao == 'pecas':
        itens, filtros = filtrar_pecas(request, itens.select_related('categoria', 'marca'))
    return render(request, 'core/catalogo_lista.html', {
        'secao': secao, 'grupo': grupo, 'secoes': visiveis, 'itens': itens, **filtros,
        'pode_adicionar': tem_permissao(request.user, grupo, 'add'),
        'pode_editar': tem_permissao(request.user, grupo, 'change'),
    })


@login_required
@user_passes_test(usuario_da_equipe)
def detalhe_catalogo(request, secao, pk):
    grupo = obter_secao(secao)
    exigir_permissao(request.user, grupo, 'view')
    item = get_object_or_404(grupo['modelo'], pk=pk)
    return render(request, 'core/catalogo_detalhe.html', {
        'secao': secao, 'item': item,
        'pode_editar': tem_permissao(request.user, grupo, 'change'),
        'pode_excluir': tem_permissao(request.user, grupo, 'delete'),
    })


@login_required
@user_passes_test(usuario_da_equipe)
def formulario_catalogo(request, secao, pk=None):
    grupo = obter_secao(secao)
    exigir_permissao(request.user, grupo, 'add' if pk is None else 'change')
    item = get_object_or_404(grupo['modelo'], pk=pk) if pk is not None else None
    form = grupo['form'](request.POST if request.method == 'POST' else None, instance=item)
    if form.is_valid():
        item = form.save()
        messages.success(request, 'Alterações salvas no catálogo.')
        return voltar_ao_catalogo(request.user, secao, grupo, pk=item.pk)

    return render(request, 'core/catalogo_form.html', {
        'secao': secao, 'grupo': grupo, 'form': form, 'item': item,
        'pode_ver': tem_permissao(request.user, grupo, 'view'),
    })


@login_required
@user_passes_test(usuario_da_equipe)
def excluir_catalogo(request, secao, pk):
    grupo = obter_secao(secao)
    exigir_permissao(request.user, grupo, 'delete')
    item = get_object_or_404(grupo['modelo'], pk=pk)
    if request.method == 'POST':
        try:
            item.delete()
        except ProtectedError:
            messages.error(request, 'Este item ainda está vinculado a peças. Altere a categoria ou marca dessas peças antes de excluir.')
            return voltar_ao_catalogo(request.user, secao, grupo, pk=pk)
        messages.success(request, 'Item excluído do catálogo.')
        return voltar_ao_catalogo(request.user, secao, grupo)

    vinculado_a_setups = secao == 'pecas' and item.setups.exists()
    return render(request, 'core/catalogo_excluir.html', {
        'secao': secao, 'item': item, 'vinculado_a_setups': vinculado_a_setups,
        'pode_ver': tem_permissao(request.user, grupo, 'view'),
    })
