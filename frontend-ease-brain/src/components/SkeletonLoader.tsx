import React from 'react';

interface SkeletonLoaderProps {
  count?: number;
  type?: 'card' | 'chart' | 'table' | 'list';
  isDark?: boolean;
}

const SkeletonLoader: React.FC<SkeletonLoaderProps> = ({ count, type, isDark = false }) => {
  const skeletonClass = `animate-pulse rounded bg-gray-200 dark:bg-slate-700 ${isDark ? 'bg-slate-700' : ''}`;
  const itemCount = count ?? 3;
  const loadingProps = { 'aria-busy': true as const, 'aria-label': 'Loading content' };

  if (!type) {
    return (
      <div
        data-testid="skeleton-loader"
        className={`${skeletonClass} h-4 w-full p-4`}
        {...loadingProps}
      />
    );
  }

  if (type === 'card') {
    return (
      <div
        data-testid="skeleton-card"
        className={`grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6 rounded p-6 animate-pulse bg-white dark:bg-slate-800`}
        {...loadingProps}
      >
        {Array.from({ length: itemCount }).map((_, idx) => (
          <div key={idx} className="rounded-2xl p-6 border shadow dark:bg-slate-700">
            <div className={`w-14 h-14 rounded-xl mb-4 ${skeletonClass}`} />
            <div className={`h-4 rounded w-3/4 mb-4 ${skeletonClass}`} />
            <div className={`h-8 rounded w-1/2 mb-2 ${skeletonClass}`} />
            <div className={`h-3 rounded w-full ${skeletonClass}`} />
          </div>
        ))}
      </div>
    );
  }

  if (type === 'chart') {
    return (
      <div data-testid="skeleton-chart" className="rounded-2xl p-6 border bg-white dark:bg-slate-800" {...loadingProps}>
        <div className={`h-6 rounded w-2/3 mb-4 ${skeletonClass}`} />
        <div className={`h-72 rounded mb-4 ${skeletonClass}`} />
      </div>
    );
  }

  if (type === 'table') {
    return (
      <div data-testid="skeleton-table" className="rounded-2xl p-6 border bg-white dark:bg-slate-800" {...loadingProps}>
        <div className={`h-6 rounded w-2/3 mb-4 ${skeletonClass}`} />
        <div className="space-y-3">
          {Array.from({ length: itemCount }).map((_, idx) => (
            <div key={idx} className="flex gap-4">
              <div className={`h-4 rounded flex-1 ${skeletonClass}`} />
              <div className={`h-4 rounded flex-1 ${skeletonClass}`} />
              <div className={`h-4 rounded flex-1 ${skeletonClass}`} />
            </div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div data-testid="skeleton-list" className="space-y-4 p-4" {...loadingProps}>
      {Array.from({ length: itemCount }).map((_, idx) => (
        <div key={idx} className="flex mb-4 rounded-lg p-4 border bg-white dark:bg-slate-700">
          <div className={`h-4 rounded w-3/4 mb-2 ${skeletonClass}`} />
          <div className={`h-3 rounded w-full ${skeletonClass}`} />
        </div>
      ))}
    </div>
  );
};

export default SkeletonLoader;
