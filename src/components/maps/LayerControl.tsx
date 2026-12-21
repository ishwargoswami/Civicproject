import React from 'react';
import { motion } from 'framer-motion';
import { X, Eye, EyeOff, AlertTriangle, Layers } from 'lucide-react';
import { MapLayer } from '../../services/mapsApi';
import { useAppDispatch, useAppSelector } from '../../store';
import { toggleLayer, setClustering } from '../../store/slices/mapsSlice';

interface LayerControlProps {
  layers: MapLayer[];
  onClose: () => void;
}

const LayerControl: React.FC<LayerControlProps> = ({ layers, onClose }) => {
  const dispatch = useAppDispatch();
  const { selectedLayers, clusteringEnabled } = useAppSelector((state) => state.maps);

  const issueLayers = layers.filter((layer) => layer.layer_type === 'issues');
  const displayLayers =
    issueLayers.length > 0
      ? issueLayers
      : [
          {
            id: 1,
            name: 'Civic Issues',
            layer_type: 'issues' as const,
            description: 'Citizen-reported civic issues with verified map pins',
          },
        ];

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.9 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 0.9 }}
      className="bg-slate-950/95 backdrop-blur-md border border-white/20 rounded-xl p-5 w-72 max-w-[calc(100vw-2rem)] shadow-2xl"
    >
      <div className="flex justify-between items-center mb-5">
        <h3 className="text-lg font-semibold text-white flex items-center space-x-2">
          <Layers className="h-5 w-5" />
          <span>Map Layers</span>
        </h3>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close layer controls"
          className="min-w-[44px] min-h-[44px] flex items-center justify-center text-gray-400 hover:text-white transition-colors"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="space-y-3 mb-5">
        {displayLayers.map((layer) => {
          const isVisible = selectedLayers.includes(layer.layer_type);
          return (
            <div
              key={layer.id}
              className={`flex items-center justify-between p-3 rounded-lg transition-all duration-200 ${
                isVisible
                  ? 'bg-white/10 border border-white/20'
                  : 'bg-white/5 hover:bg-white/10'
              }`}
            >
              <div className="flex items-center space-x-3">
                <div className={`p-2 rounded-lg ${isVisible ? 'bg-white/10' : 'bg-white/5'}`}>
                  <AlertTriangle className="h-4 w-4 text-red-400" />
                </div>
                <div>
                  <p className="text-sm font-medium text-white">{layer.name}</p>
                  <p className="text-xs text-gray-400">{layer.description}</p>
                </div>
              </div>

              <button
                type="button"
                onClick={() => dispatch(toggleLayer(layer.layer_type))}
                aria-label={isVisible ? 'Hide issues layer' : 'Show issues layer'}
                className={`p-2 rounded-lg transition-colors ${
                  isVisible
                    ? 'text-white bg-white/10 hover:bg-white/20'
                    : 'text-gray-400 hover:text-white hover:bg-white/10'
                }`}
              >
                {isVisible ? <Eye className="h-4 w-4" /> : <EyeOff className="h-4 w-4" />}
              </button>
            </div>
          );
        })}
      </div>

      <div className="border-t border-white/10 pt-4">
        <h4 className="text-sm font-medium text-white mb-3">Map Settings</h4>
        <div className="flex items-center justify-between p-3 bg-white/5 rounded-lg">
          <div>
            <p className="text-sm font-medium text-white">Marker Clustering</p>
            <p className="text-xs text-gray-400">Group nearby issue pins</p>
          </div>
          <button
            type="button"
            onClick={() => dispatch(setClustering(!clusteringEnabled))}
            aria-label="Toggle marker clustering"
            className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
              clusteringEnabled ? 'bg-blue-500' : 'bg-gray-600'
            }`}
          >
            <span
              className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                clusteringEnabled ? 'translate-x-6' : 'translate-x-1'
              }`}
            />
          </button>
        </div>
      </div>

      <div className="mt-4 p-3 bg-white/5 rounded-lg border border-white/10 flex items-center space-x-2 text-xs">
        <div className="w-3 h-3 bg-red-500 rounded-full" />
        <span className="text-gray-300">Pinned Civic Issues</span>
      </div>
    </motion.div>
  );
};

export default LayerControl;
