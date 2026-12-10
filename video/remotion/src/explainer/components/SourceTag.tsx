import {color, size, space, stroke} from '../../shared/theme';
import {body} from '../kit';
import type {SourceTagProps} from '../props';

export const SourceTag: React.FC<SourceTagProps> = ({publisher, title}) => (
  <div style={{...body(size.source, 400), color: color.muted, borderTop: `${stroke.thin}px solid ${color.line}`, paddingTop: space.xs / 2, whiteSpace: 'nowrap'}}>
    {publisher}, {title}
  </div>
);
