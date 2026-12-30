# Four Stars para Omarchy

Um tema escuro para Omarchy inspirado em Dragon Ball. Combina azul-noite, texto em marfim e contornos de janela em âmbar com um fundo que acompanha a luz do dia.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="goku-shenron.png">
  <img src="four-stars.gif" alt="Goku vê Shenron sobre o mar. O seletor do Omarchy mostra céus noturnos e uma fogueira na neve." width="960">
</picture>

[English](../README.md) · [Capa estática](goku-shenron.png) · [Seletor com as paisagens incluídas](selector.png) · [Transferir](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest)

A apresentação mostra uma coleção pessoal. **A instalação inclui três paisagens originais e o Atlantic Light**, um farol com cinco fases solares. Os fundos de Dragon Ball em resolução original continuam privados.

## Instalar

No Omarchy, usa uma conta normal com Bash, Python 3.11 ou superior e o systemd da sessão. O instalador mantém o tema e o fundo atuais.

```bash
git clone --depth 1 https://github.com/fabiocostagomes/four-stars-omarchy.git
cd four-stars-omarchy
bash install.sh --dry-run
bash install.sh
```

1. Prime <kbd>Super</kbd> + <kbd>Ctrl</kbd> + <kbd>T</kbd> e escolhe **Four Stars Omarchy**.
2. Abre o seletor com <kbd>Super</kbd> + <kbd>Ctrl</kbd> + <kbd>W</kbd>. Percorre os fundos com as setas e confirma com <kbd>Enter</kbd>.

Para instalar apenas os fundos fixos e o atualizador, usa `bash install.sh --base-only` no último passo. Podes acrescentar o farol mais tarde com `bash install.sh`. Também podes descarregar o pacote `Four-Stars-Omarchy.zip` da [última versão](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest) e executar o instalador sem rede depois de extrair o ZIP.

## Escolher uma paisagem

| Fundo | O que aparece no ecrã |
| --- | --- |
| [Alpenglow](../backgrounds/1-alpenglow.jpg) | A última luz sobre uma montanha e um lago. |
| [Ember Dunes](../backgrounds/2-ember-dunes.jpg) | Dunas com as cristas iluminadas pelo sol. |
| [Night River](../backgrounds/3-night-river.jpg) | Uma cabana junto ao rio, sob a aurora boreal. |
| [Atlantic Light](../solar/4-dusk.jpg) | Um farol na costa atlântica, com cinco fases solares. |

O farol passa pelo [amanhecer](../solar/1-dawn.jpg), [dia](../solar/2-day.jpg), [pôr do sol](../solar/3-sunset.jpg), [crepúsculo](../solar/4-dusk.jpg) e [noite](../solar/5-night.jpg). As cinco imagens ocupam uma única posição no seletor. Na sessão, o horário e as fases visíveis dependem da latitude e da época do ano.

O temporizador chama um serviço breve em cada transição solar. O serviço atualiza a miniatura, mas só muda a imagem no ecrã quando tens o farol selecionado. Recalcula o horário à meia-noite UTC e quando o relógio ou o fuso horário mudam. O temporizador mantém o computador suspenso.

O cálculo é local. A prioridade é a localização que definires, seguida da localização já configurada no Omarchy para a meteorologia e do fuso horário do sistema. Se nenhuma estiver disponível, usa Lisboa. Para definires outra cidade, guarda as coordenadas em `~/.config/four-stars-omarchy/location.json`, por exemplo `{"latitude": 51.51, "longitude": -0.13}` para Londres. Aplica a mudança com `systemctl --user start four-stars-omarchy-solar.service`.

Guarda os teus fundos pessoais em `~/.config/omarchy/backgrounds/four-stars-omarchy/`. O ficheiro `4-atlantic-light.jpg` fica reservado para o serviço solar. Se quiseres remover o complemento, escolhe um fundo fixo e executa `bash omarchy/uninstall.sh` na pasta do projeto.

## Atualizar e verificar

O comando `four-stars-omarchy-update` é instalado em `~/.local/bin`. As atualizações em linha são manuais e usam o GitHub CLI autenticado. Também podes extrair o novo ZIP e executar `bash install.sh` na pasta extraída. Depois da atualização, volta a selecionar o tema para atualizar a sessão aberta.

| Comando | Resultado |
| --- | --- |
| `four-stars-omarchy-update --source` | Mostra o repositório e o pacote usados por esta instalação. |
| `four-stars-omarchy-update --check` | Consulta a versão estável mais recente. |
| `four-stars-omarchy-update` | Descarrega a versão, verifica a soma SHA-256 e instala a atualização. |
| `four-stars-omarchy-update --doctor` | Verifica os ficheiros locais, o temporizador e a cópia anterior. |
| `four-stars-omarchy-update --performance` | Consulta o espaço em disco e as últimas medições do serviço. |
| `four-stars-omarchy-update --rollback` | Repõe a versão anterior guardada após uma atualização, sem usar a rede. |

A cópia anterior fica em `~/.local/state/four-stars-omarchy/previous.zip`. O instalador interrompe a atualização se detetar alterações locais nos ficheiros que iria substituir.

## Atualizar uma coleção local já instalada

Se já usas o Four Stars 1.1.0 com o comando `four-stars-update`, escolhe **Four-Stars-Local.zip**. Este pacote atualiza o código e mantém as imagens, a paleta, o agrupamento e as definições solares do computador. Para uma instalação nova, escolhe **Four-Stars-Omarchy.zip**.

Na primeira mudança para este repositório, transfere `Four-Stars-Local.zip` e `SHA256SUMS.txt` da [mesma versão](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest). Na pasta onde guardaste os dois ficheiros, executa os comandos seguintes.

```bash
four-stars-update --offline ./Four-Stars-Local.zip "$(awk '$2 == "Four-Stars-Local.zip" {print $1}' SHA256SUMS.txt)"
four-stars-update --source
four-stars-update --doctor
```

Daí em diante, usa `four-stars-update --check` para consultar as atualizações e `four-stars-update` para as instalar. Ambas as instalações usam este repositório. A reposição da versão 1.1.0 também repõe o atualizador antigo. Conserva o ZIP verificado para poderes repetir a instalação sem rede.

A coleção local permite agrupar as variantes com `--group` e voltar a mostrá-las com `--show-all`. Se ativares a chuva com `four-stars-update --rain-on`, o serviço envia ao Open-Meteo as coordenadas arredondadas a uma casa decimal, uma vez por dia. Podes desativar a consulta com `four-stars-update --rain-off`. Se faltar a previsão, o fundo segue o ciclo solar local.

## Desenvolvimento

Para testar o projeto e preparar os dois ZIP e o ficheiro `SHA256SUMS.txt` na pasta `dist/`, executa `bash scripts/check.sh` com Python 3.11 ou superior, `zip` e `unzip`. Os testes de instalação usam pastas temporárias.

As [notas sobre as ilustrações](artwork.md) descrevem as oito paisagens incluídas e a apresentação. A [licença MIT](../LICENSE) abrange o código, a [paleta](../colors.toml) e as paisagens originais. O GIF e a capa de Dragon Ball ficam de fora desta licença. O Four Stars é um projeto independente de fãs.
