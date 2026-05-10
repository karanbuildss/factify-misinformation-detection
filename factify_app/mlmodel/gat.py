import torch
from torch import nn
from torch.nn import functional as F


class SimpleGATLayer(nn.Module):
    def __init__(self, input_dim, output_dim, dropout=0.2):
        super().__init__()
        self.linear = nn.Linear(input_dim, output_dim, bias=False)
        self.attention_source = nn.Parameter(torch.empty(output_dim))
        self.attention_target = nn.Parameter(torch.empty(output_dim))
        self.dropout = nn.Dropout(dropout)

        nn.init.xavier_uniform_(self.linear.weight)
        nn.init.xavier_uniform_(self.attention_source.unsqueeze(0))
        nn.init.xavier_uniform_(self.attention_target.unsqueeze(0))

    def forward(self, features, edge_index):
        node_count = features.size(0)
        transformed = self.linear(features)

        source_nodes = edge_index[0]
        target_nodes = edge_index[1]

        attention_logits = (
            (transformed[source_nodes] * self.attention_source).sum(dim=1)
            + (transformed[target_nodes] * self.attention_target).sum(dim=1)
        )
        attention_logits = F.leaky_relu(attention_logits, negative_slope=0.2)

        attention_weights = torch.zeros_like(attention_logits)
        for node_index in range(node_count):
            incoming_mask = target_nodes == node_index
            if incoming_mask.any():
                attention_weights[incoming_mask] = F.softmax(
                    attention_logits[incoming_mask],
                    dim=0,
                )

        attention_weights = self.dropout(attention_weights)
        output = torch.zeros_like(transformed)
        output.index_add_(
            0,
            target_nodes,
            transformed[source_nodes] * attention_weights.unsqueeze(1),
        )

        return output


class FactifyGAT(nn.Module):
    def __init__(self, input_dim, hidden_dim, output_dim, dropout=0.2):
        super().__init__()
        self.gat1 = SimpleGATLayer(input_dim, hidden_dim, dropout=dropout)
        self.gat2 = SimpleGATLayer(hidden_dim, output_dim, dropout=dropout)
        self.dropout = nn.Dropout(dropout)

    def forward(self, features, edge_index):
        x = self.gat1(features, edge_index)
        x = F.elu(x)
        x = self.dropout(x)
        x = self.gat2(x, edge_index)
        return x
