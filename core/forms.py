from hashlib import sha256

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm

from .models import Categoria, Marca, Peca, Perfil, Setup


class CadastroUsuarioForm(UserCreationForm):

    first_name = forms.CharField(
        label='Nome completo',
        max_length=150,
        required=True
    )

    email = forms.EmailField(
        label='E-mail',
        max_length=254,
        widget=forms.EmailInput(attrs={'autocomplete': 'email'})
    )

    telefone = forms.CharField(
        label='Telefone (opcional)',
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={'type': 'tel', 'autocomplete': 'tel'})
    )

    class Meta:
        model = User
        fields = [
            'first_name',
            'email',
            'telefone',
            'password1',
            'password2'
        ]

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Já existe uma conta com este e-mail.')
        return email

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.username = 'email-' + sha256(usuario.email.encode('utf-8')).hexdigest()
        if commit:
            usuario.save()
            self.save_m2m()
        return usuario


class LoginEmailForm(forms.Form):
    email = forms.EmailField(
        label='E-mail',
        max_length=254,
        widget=forms.EmailInput(attrs={'autocomplete': 'username', 'autofocus': True})
    )
    password = forms.CharField(
        label='Senha',
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'current-password'})
    )

    def __init__(self, request=None, **kwargs):
        super().__init__(**kwargs)
        self.request = request
        self.usuario = None

    def clean(self):
        dados = super().clean()
        email = dados.get('email')
        senha = dados.get('password')
        if not email or not senha:
            return dados

        usuarios = list(User.objects.filter(email__iexact=email.lower()).values_list('username', flat=True)[:2])
        if len(usuarios) == 1:
            self.usuario = authenticate(self.request, username=usuarios[0], password=senha)
        else:
            User().set_password(senha)
        if self.usuario is None:
            raise forms.ValidationError('E-mail ou senha incorretos.')
        return dados

    def get_user(self):
        return self.usuario


class PerfilForm(forms.ModelForm):
    nome_completo = forms.CharField(
        label='Nome completo',
        max_length=150,
        widget=forms.TextInput(attrs={'autocomplete': 'name'})
    )

    class Meta:
        model = Perfil
        fields = ['nome_completo', 'telefone']
        labels = {'telefone': 'Telefone (opcional)'}
        widgets = {'telefone': forms.TextInput(attrs={'type': 'tel', 'autocomplete': 'tel'})}


class PecaForm(forms.ModelForm):
    class Meta:
        model = Peca
        fields = ['nome', 'categoria', 'marca', 'preco', 'descricao', 'ativo']
        labels = {'preco': 'Preço (R$)', 'descricao': 'Descrição'}
        localized_fields = ['preco']
        help_texts = {'preco': 'Ex.: 249,90'}
        widgets = {
            'preco': forms.TextInput(attrs={'inputmode': 'decimal'}),
            'descricao': forms.Textarea(attrs={'rows': 4}),
        }


class CategoriaForm(forms.ModelForm):
    class Meta:
        model = Categoria
        fields = ['nome']


class MarcaForm(forms.ModelForm):
    class Meta:
        model = Marca
        fields = ['nome']


class NomeSetupForm(forms.ModelForm):
    class Meta:
        model = Setup
        fields = ['nome']
        labels = {'nome': 'Nome do setup'}
        widgets = {'nome': forms.TextInput(attrs={'placeholder': 'Dê um nome ao seu setup'})}


class PecasSetupField(forms.ModelMultipleChoiceField):
    def label_from_instance(self, peca):
        situacao = '' if peca.ativo else ' (inativa)'
        return f'{peca.categoria} — {peca.nome} · {peca.marca}{situacao}'


class SetupForm(NomeSetupForm):
    pecas = PecasSetupField(
        queryset=Peca.objects.none(),
        label='Peças do setup',
        required=False,
        widget=forms.CheckboxSelectMultiple()
    )

    class Meta(NomeSetupForm.Meta):
        fields = ['nome', 'pecas']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        pecas = Peca.objects.filter(ativo=True)
        if self.instance.pk:
            pecas_salvas = self.instance.pecas.values('pk')
            pecas = pecas | Peca.objects.filter(pk__in=pecas_salvas)
        self.fields['pecas'].queryset = pecas.select_related(
            'categoria', 'marca'
        ).order_by('categoria__nome', 'nome')

    def clean_pecas(self):
        pecas = self.cleaned_data['pecas']
        categorias = set()
        for peca in pecas:
            if peca.categoria_id in categorias:
                raise forms.ValidationError('Selecione apenas uma peça de cada categoria.')
            categorias.add(peca.categoria_id)
        return pecas
