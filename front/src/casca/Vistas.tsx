// As tres telas do que ja aconteceu, numa aba so do menu: os botoes que trocam
// de uma para a outra. O campeonato escolhido vai junto, se a outra o tiver.

import { endereco, type IdDaAba, type Rota, VISTAS } from "../navegacao";
import controlesCss from "../ui/controles.module.css";
import { cx } from "../ui/cx";
import { type ItemDoMenu, slug } from "../util/ligas";
import css from "./Casca.module.css";

export function Vistas({
  rota,
  porAba,
}: {
  rota: Rota;
  porAba: Partial<Record<IdDaAba, ItemDoMenu[]>>;
}) {
  if (!VISTAS.some(v => v.id === rota.aba)) return null;
  return (
    <nav className={cx(controlesCss.chips, css.vistas)} aria-label="O que ver">
      {VISTAS.map(v => {
        const tem = porAba[v.id]?.some(i => slug(i.liga) === rota.campeonato);
        const atual = v.id === rota.aba;
        return (
          <a
            key={v.id}
            href={endereco(v.id, tem ? rota.campeonato : null)}
            className={cx(controlesCss.chip, atual ? controlesCss.on : undefined)}
            aria-current={atual ? "page" : undefined}
          >
            {v.vista}
          </a>
        );
      })}
    </nav>
  );
}
