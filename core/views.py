from django.contrib import messages
from django.db.models import Prefetch
from django.shortcuts import redirect, render

from .models import Categoria, Peca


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
        messages.info(request, 'Veja uma prévia do perfil. O salvamento de setups está em desenvolvimento.')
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


def login_view(request):
    if request.method == 'POST':
        messages.info(request, 'Veja uma prévia do perfil. O cadastro e o login estão em desenvolvimento.')
        return redirect('core:perfil')

    return render(request, 'core/login.html')


def perfil(request):
    setups = []
    if request.user.is_authenticated:
        pecas = Peca.objects.select_related('categoria', 'marca')
        setups = request.user.setups.order_by('-data_criacao').prefetch_related(
            Prefetch('pecas', queryset=pecas)
        )

    return render(request, 'core/perfil.html', {'setups': setups})
