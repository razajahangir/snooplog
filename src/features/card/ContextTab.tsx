import type { Card } from '../../types'
import { DependsField } from './DependsField'
import { LinksField } from './LinksField'
import { ModuleField } from './ModuleField'

export function ContextTab({ card }: { card: Card }) {
  return (
    <div className="flex flex-col gap-8">
      <ModuleField card={card} />
      <DependsField card={card} />
      <LinksField card={card} />
    </div>
  )
}
