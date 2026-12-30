# Four Stars para Omarchy

Um tema em azul-noite, com texto em marfim e contornos de janela em tons de âmbar. Podes escolher entre três paisagens fixas e um farol que acompanha a luz do dia.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="selector.png">
  <img src="four-stars.gif" alt="O seletor passa das dunas para o rio e para o farol. A luz na costa muda entre o crepúsculo, a noite, a madrugada, o dia e o pôr do sol." width="960">
</picture>

[English](../README.md) · [Captura do seletor](selector.png) · [Transferir](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest) · [Licença MIT](../LICENSE)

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

O farol passa pelo [amanhecer](../solar/1-dawn.jpg), [dia](../solar/2-day.jpg), [pôr do sol](../solar/3-sunset.jpg), [crepúsculo](../solar/4-dusk.jpg) e [noite](../solar/5-night.jpg). As cinco imagens ocupam uma única posição no seletor. O GIF mostra a passagem do tempo de forma acelerada. Na sessão, o horário e as fases visíveis dependem da latitude e da época do ano.

O temporizador chama um serviço breve em cada transição solar. O serviço atualiza a miniatura, mas só muda a imagem no ecrã quando tens o farol selecionado. Recalcula o horário à meia-noite UTC e quando o relógio ou o fuso horário mudam. O temporizador mantém o computador suspenso.

O cálculo é local. A prioridade é a localização que definires, seguida da localização já configurada no Omarchy para a meteorologia e do fuso horário do sistema. Se nenhuma estiver disponível, usa Lisboa. Para definires outra cidade, guarda as coordenadas em `~/.config/four-stars-omarchy/location.json`, por exemplo `{"latitude": 51.51, "longitude": -0.13}` para Londres. Aplica a mudança com `systemctl --user start four-stars-omarchy-solar.service`.

Guarda os teus fundos pessoais em `~/.config/omarchy/backgrounds/four-stars-omarchy/`. O ficheiro `4-atlantic-light.jpg` fica reservado para o serviço solar. Se quiseres remover o complemento, escolhe um fundo fixo e executa `bash omarchy/uninstall.sh` na pasta do projeto.

## Atualizar e verificar

O comando `four-stars-omarchy-update` é instalado em `~/.local/bin`. As atualizações em linha são manuais e usam o GitHub CLI autenticado. Também podes extrair o novo ZIP e executar `bash install.sh` na pasta extraída. Depois da atualização, volta a selecionar o tema para atualizar a sessão aberta.

| Comando | Resultado |
| --- | --- |
| `four-stars-omarchy-update --check` | Consulta a versão estável mais recente. |
| `four-stars-omarchy-update` | Descarrega a versão, verifica a soma SHA-256 e instala a atualização. |
| `four-stars-omarchy-update --doctor` | Verifica os ficheiros locais, o temporizador e a cópia anterior. |
| `four-stars-omarchy-update --performance` | Consulta o espaço em disco e as últimas medições do serviço. |
| `four-stars-omarchy-update --rollback` | Repõe a versão anterior guardada após uma atualização, sem usar a rede. |

A cópia anterior fica em `~/.local/state/four-stars-omarchy/previous.zip`. O instalador interrompe a atualização se detetar alterações locais nos ficheiros que iria substituir.

Para testar o projeto e preparar o ZIP na pasta `dist/`, executa `bash scripts/check.sh` com Python 3.11 ou superior, `zip` e `unzip`. Os testes de instalação usam pastas temporárias.

Consulta a [paleta](../colors.toml), as [instruções de geração das ilustrações](artwork.md) e os [testes](../tests). O Four Stars é um projeto independente com [licença MIT](../LICENSE).
