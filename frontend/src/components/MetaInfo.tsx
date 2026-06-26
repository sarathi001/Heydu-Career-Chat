import type { MetaFrame } from '../types';

interface Props {
  meta: MetaFrame;
}

export function MetaInfo({ meta }: Props) {
  const entityList = Object.entries(meta.entities).flatMap(([label, values]) =>
    values.map((v) => `${label}: ${v}`)
  );

  return (
    <div className="meta-info">
      <div className="meta-row">
        <span className="meta-label">Intent</span>
        <span className="meta-value">{meta.intent.replace(/_/g, ' ')}</span>
      </div>
      {entityList.length > 0 && (
        <div className="meta-row">
          <span className="meta-label">Detected</span>
          <span className="meta-value">{entityList.join(' · ')}</span>
        </div>
      )}
      <div className="meta-row">
        <span className="meta-label">Location</span>
        <span className="meta-value">
          {meta.defaults.location}
          {meta.defaults.location_was_default && (
            <span className="meta-tag">default</span>
          )}
        </span>
      </div>
      <div className="meta-row">
        <span className="meta-label">Timeframe</span>
        <span className="meta-value">
          {meta.defaults.timeframe}
          {meta.defaults.timeframe_was_default && (
            <span className="meta-tag">default</span>
          )}
        </span>
      </div>
    </div>
  );
}
