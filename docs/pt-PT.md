# Four Stars para Omarchy

Um tema escuro inspirado em Dragon Ball, com contornos de janela em âmbar e texto em marfim sobre azul-noite. Podes instalar a coleção que vês no GIF, escolher as paisagens originais ou ter as duas edições no mesmo computador.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="goku-shenron.png">
  <img src="four-stars.gif" alt="Goku vê Shenron sobre o mar. O seletor do Omarchy mostra céus noturnos e uma fogueira na neve." width="960">
</picture>

[English](../README.md) · [Roteiro](../ROADMAP.md) · [Protetores de ecrã](#protetores-de-ecrã) · [Capa estática](goku-shenron.png) · [Seletor de paisagens](selector.png) · [Versões e somas de verificação](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest)

## Instalar

| Pacote para transferir | Fundos | Nome no Omarchy |
| --- | --- | --- |
| **[Dragon Ball 4K](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest/download/Four-Stars-Dragon-Ball-4K.zip)** | 25 fundos fixos e 5 conjuntos dinâmicos | Dragon Ball |
| **[Four Stars Omarchy](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest/download/Four-Stars-Omarchy.zip)** | 3 paisagens e o farol com ciclo solar | Four Stars Omarchy |

Extrai o ZIP para uma pasta nova e abre lá um terminal. Usa a tua conta normal do Omarchy. Os dois instaladores funcionam sem rede com Bash, Python 3.11 ou superior e o systemd da sessão. Ambos preservam o tema e o fundo atuais.

```bash
bash install.sh --dry-run
bash install.sh
```

1. Prime <kbd>Super</kbd> + <kbd>Ctrl</kbd> + <kbd>T</kbd> e escolhe o tema.
2. Abre o seletor com <kbd>Super</kbd> + <kbd>Ctrl</kbd> + <kbd>W</kbd>. Percorre os fundos com as setas e confirma com <kbd>Enter</kbd>.

Para teres apenas os fundos fixos, usa `bash install.sh --base-only` na primeira instalação. Podes acrescentar os conjuntos dinâmicos mais tarde com `bash install.sh`.

<details>
<summary>Instalar com Git</summary>

```bash
git clone --depth 1 https://github.com/fabiocostagomes/four-stars-omarchy.git
cd four-stars-omarchy
bash install.sh --dragon-ball
```

O instalador usa `curl` para transferir a versão correspondente. Só aproveita os [30 JPEG verificados](../collection/JPEG.sha256) do ZIP. O código vem da tua cópia do projeto. Para reutilizares um ZIP já transferido, acrescenta `--artwork /caminho/Four-Stars-Dragon-Ball-4K.zip`. Para a edição de paisagens, executa `bash install.sh` sem opções.

</details>

## Dragon Ball

A Nuvem Mágica, o Shenron, o Eclipse de Vegeta, a Kame House e o Monte Paozu acompanham a luz do dia. Um único temporizador atualiza as cinco miniaturas. A imagem no ecrã só muda quando tens um fundo dinâmico selecionado. O ciclo solar funciona sem rede. A Kame House tem também uma cena de primavera que respeita o hemisfério local.

O seletor começa com **13 fundos fixos e 5 conjuntos dinâmicos**. As variantes relacionadas ficam agrupadas e o fundo fixo em uso continua visível. O pacote contém 30 JPEG de 3840 × 2160. A Kame House ao crepúsculo também é o segundo fundo fixo, pelo que há 29 ilustrações distintas.

| Comando | Resultado |
| --- | --- |
| `four-stars-update --show-all` | Mostra os 25 fundos fixos e os 5 conjuntos dinâmicos. |
| `four-stars-update --group` | Volta a agrupar as variantes. |
| `four-stars-update --rain-on` | Ativa a chuva na Kame House. |
| `four-stars-update --rain-off` | Volta ao ciclo solar sem rede. |

A chuva vem desativada. Se a ativares, o serviço usa `curl` para enviar coordenadas arredondadas a uma casa decimal ao [Open-Meteo](https://open-meteo.com/) uma vez por dia UTC. Se faltar a previsão, o fundo segue o ciclo solar. Para definires a localização da edição Dragon Ball, guarda as coordenadas em `~/.config/four-stars/location.json` no formato descrito abaixo e executa `systemctl --user start four-stars-kame.service`.

Podes acrescentar fundos com nomes próprios em `~/.config/omarchy/backgrounds/dragon-ball/`. Consulta as [notas sobre a coleção](../collection/ARTWORK.md).

## Protetores de ecrã

A edição Dragon Ball inclui quatro animações silenciosas em Quickshell. Procura **Four Stars** no lançador de aplicações ou executa `four-stars-saver menu`. Escolhe **Ver** para experimentar, **Fixar** para manter um favorito ou **Rotação automática** para alternar entre os quatro.

| 1 · Four Stars | 2 · Dragon Radar |
|:---:|:---:|
| ![Esfera âmbar formada por caracteres de terminal](screensavers/four-stars.jpg) | ![O feixe verde do radar deteta sete sinais](screensavers/dragon-radar.jpg) |
| **3 · Kame House** | **4 · Super Guerreiro** |
| ![O luar e a luz da janela refletem-se no mar](screensavers/kame-house.jpg) | ![O cabelo de Son Goku fica dourado e as rochas levitam](screensavers/super-saiyan.jpg) |

Para ligar as animações à opção **Sistema → Screensaver** e ao arranque por inatividade do Omarchy, executa `four-stars-saver enable` uma vez. Esta integração é opcional. Acrescenta um bloco identificado ao `~/.bash_profile` para os dois comandos de arranque que o Omarchy executa com Bash. Só tem efeito quando o tema Dragon Ball está ativo. Para remover o bloco, usa `four-stars-saver disable`.

A rotação avança uma posição por arranque, depois de aparecer o primeiro fotograma. Cada computador guarda a sua posição. Podes ver uma pré-visualização ou fixar uma animação sem perder a vez da seguinte. A transformação do Son Goku repete-se a cada 18 segundos. Para sair, move o rato ou prime uma tecla.

| Comando | Resultado |
| --- | --- |
| `four-stars-saver status` | Mostra o modo, o estado da integração e o próximo protetor. |
| `four-stars-saver preview super-saiyan` | Mostra a transformação. |
| `four-stars-saver select kame-house` | Fixa a Kame House. Também podes usar `four-stars`, `dragon-radar` ou `super-saiyan`. |
| `four-stars-saver select auto` | Retoma a rotação. |
| `four-stars-saver power auto` | Segue o estado da bateria do computador. Usa `eco` ou `normal` para fixar o perfil. |
| `four-stars-saver performance` | Consulta a última medição de cada um dos quatro protetores. |
| `four-stars-update --compatibility` | Verifica a integração atual com o Omarchy sem abrir o protetor. |

### Bateria e desempenho

O modo automático reduz para metade a frequência de desenho quando a bateria do computador está a descarregar. Mantém a resolução, a duração da animação e os ficheiros dos fundos. Enquanto o protetor estiver visível, verifica a alimentação a cada três segundos. Podes também escolher o perfil de energia no menu dos protetores.

Ao fechar, cada protetor guarda apenas a última medição em `~/.local/state/four-stars/performance-*.json`. A CPU é a média do processo Quickshell, em que 100% corresponde a um núcleo lógico. A RAM é o pico de memória residente. A GPU soma o tempo dos motores DRM desse processo, em milissegundos por segundo. Vários motores podem trabalhar em simultâneo. Se faltarem contadores, aparece **indisponível**. O relatório exclui o compositor e o processo de medição. Se fechares o protetor antes de haver uma amostra válida, mantém-se o último resultado. Os dados ficam no computador.

### Atualizações do Omarchy

A edição Dragon Ball instala `~/.config/omarchy/hooks/post-update.d/four-stars-compat`. Com a integração ativa, verifica os comandos do menu e da inatividade, as ferramentas e o perfil de início de sessão após cada atualização do Omarchy. Quando o tema Dragon Ball está selecionado, confirma também que o Bash encontra o protetor certo. Em caso de problema, avisa sem alterar as tuas definições. Para o diagnóstico completo, executa `four-stars-update --doctor`.

As animações usam a sessão Wayland, o Quickshell, o `omarchy-shell` e o `omarchy-menu-select` do Omarchy. Funcionam sem rede e só correm durante a apresentação. O Omarchy continua a gerir os tempos de inatividade e o bloqueio. Se tiveres o protetor automático desligado ou a opção **Manter acordado** ativa, podes iniciar uma animação pelo menu com a sessão desbloqueada. O protetor de ecrã não substitui o bloqueio.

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

Usa `four-stars-update` para Dragon Ball e `four-stars-omarchy-update` para as paisagens. Ambos ficam em `~/.local/bin`. A partir da 1.4.1, ambos usam `curl` para consultar a API pública do GitHub a pedido. Dispensam conta e GitHub CLI. A soma SHA-256 de cada transferência tem de coincidir com a publicada pelo GitHub. Se a API estiver indisponível ou atingir o limite de pedidos, podes usar o método sem rede descrito abaixo.

| Dragon Ball | Paisagens | Ação |
| --- | --- | --- |
| `four-stars-update --check` | `four-stars-omarchy-update --check` | Verificar se há atualizações. |
| `four-stars-update` | `four-stars-omarchy-update` | Transferir, verificar a soma SHA-256 e atualizar. |
| `four-stars-update --source` | `four-stars-omarchy-update --source` | Ver o repositório e o pacote usado. |
| `four-stars-update --doctor` | `four-stars-omarchy-update --doctor` | Verificar os ficheiros, o temporizador e a cópia anterior. |
| `four-stars-update --performance` | `four-stars-omarchy-update --performance` | Consultar o espaço em disco, os dados do serviço e, em Dragon Ball, as medições dos protetores. |
| `four-stars-update --rollback` | `four-stars-omarchy-update --rollback` | Repor a versão anterior sem rede. |

As atualizações de Dragon Ball usam **Four-Stars-Local.zip** e conservam os JPEG instalados. O ZIP completo serve para a primeira instalação ou para recuperar imagens em falta. O atualizador guarda uma versão anterior em `~/.local/state/four-stars/previous.zip` ou `~/.local/state/four-stars-omarchy/previous.zip`. Os ficheiros editados ficam protegidos. Para retirar o complemento solar, escolhe um fundo fixo e executa `bash omarchy/uninstall.sh` na pasta da respetiva edição.

<details>
<summary>Atualizar sem rede ou migrar das versões 1.1.0 a 1.4.0 de Dragon Ball sem GitHub CLI</summary>

Transfere `Four-Stars-Local.zip` e `SHA256SUMS.txt` da [mesma versão](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest). Na pasta onde guardaste os dois ficheiros, executa os seguintes comandos.

```bash
four-stars-update --offline ./Four-Stars-Local.zip "$(awk '$2 == "Four-Stars-Local.zip" {print $1}' SHA256SUMS.txt)"
four-stars-update --source
four-stars-update --doctor
```

A reposição da versão 1.1.0 também repõe o atualizador antigo. Conserva o ZIP verificado para poderes repetir a instalação sem rede.

</details>

## Desenvolvimento

O comando `bash scripts/check.sh` testa as duas edições em pastas temporárias e cria os pacotes das paisagens e das atualizações na pasta `dist/`. Para criar também o pacote 4K, indica um [ZIP completo de Dragon Ball](https://github.com/fabiocostagomes/four-stars-omarchy/releases/latest/download/Four-Stars-Dragon-Ball-4K.zip) ou a pasta com os mesmos JPEG. Precisas de Python 3.11 ou superior, `zip` e `unzip`.

```bash
bash scripts/check.sh --dragon-ball /caminho/Four-Stars-Dragon-Ball-4K.zip
(cd dist && sha256sum --strict --check SHA256SUMS.txt)
```

O [GitHub Actions](https://github.com/fabiocostagomes/four-stars-omarchy/actions/workflows/checks.yml) executa os testes em Python 3.11 e 3.13 nas alterações à `main`, nas etiquetas de versão, nos pedidos de integração e nas publicações. Quando é publicada uma versão, reconstrói os três pacotes, verifica os 30 JPEG e compara as somas de verificação com as dos ficheiros públicos.

Para testar a rotação, a saída por teclado e rato e o bloqueio simulado numa sessão isolada do Sway, executa `bash scripts/check-screensavers.sh`. Acrescenta `--installed` para testar uma cópia da instalação local. Para testar o modo Retina, usa `SAVER_TEST_MODE=2880x1800 SAVER_TEST_SCALE=2 bash scripts/check-screensavers.sh`. Usa `SAVER_TEST_POWER=eco` para testar o perfil económico e `SAVER_TEST_RENDERER=gles2` para pedir aceleração gráfica em sistemas compatíveis. O modo por software usado por predefinição não fornece contadores de GPU por protetor. Este teste opcional usa Sway, Quickshell, D-Bus, `jq`, `grim` e `wtype`.

A [licença MIT](../LICENSE) abrange o código, a [paleta](../colors.toml) e as [paisagens originais](artwork.md). As [ilustrações de Dragon Ball](../collection/ARTWORK.md), os desenhos e capturas dos protetores de ecrã, o GIF e a capa ficam de fora desta licença. O Four Stars é um projeto independente de fãs.
