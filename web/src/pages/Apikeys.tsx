/* eslint-disable react-hooks/exhaustive-deps */
import { useEffect, useState } from "react";
import maskCharacter from "../utils/common/maskCharacter.js";
import { DataGrid } from "@mui/x-data-grid";
import Snackbar from "@mui/material/Snackbar";
import Alert from "@mui/material/Alert";
import Paper from "@mui/material/Paper";
import TableSkeleton from "../components/Skeleton/TableLoader.js";
import SuspenseLoader from "../components/Skeleton/SuspenseLoader.js";
import Heading from "../components/Heading";
import NoAPIKeys from "../components/Apikeys/NoAPIKeys";
import dayjs from "dayjs";
import {
  useGenerateAPIKeyMutation,
  useGetAPIKeyQuery,
} from "../store/features/APIKeys/api";
import { CircularProgress } from "@mui/material";

const columns = [
  {
    field: "key",
    headerName: "Token",
    flex: 1,
    valueGetter: (params: any) => {
      const masked = maskCharacter(String(params?.value), "*", 4);
      return masked;
    },
  },
  {
    field: "created_at",
    headerName: "Created At",
    flex: 1,
    valueGetter: (params) => {
      const format = "YYYY-MM-DD HH:mm:ss";
      const date = new Date(params?.value);
      return dayjs(date).format(format);
    },
  },
  {
    field: "created_by",
    headerName: "Created by",
    flex: 1,
  },
];

const ApiTokens = () => {
  const [newApiToken, setNewApiToken] = useState("");
  const [pageSize, setPageSize] = useState(10);
  const [page, setPage] = useState(0);
  const meta = {
    limit: pageSize,
    offset: pageSize * page,
  };
  const { data, isLoading, isError, refetch } = useGetAPIKeyQuery(meta);
  const [triggerGenerateAPIKey, { isLoading: generateLoading }] =
    useGenerateAPIKeyMutation();

  useEffect(() => {
    if (!isLoading) refetch();
  }, [page, pageSize]);

  useEffect(() => {
    if (data?.meta) setPageSize(Number(data?.meta?.page?.limit));
  }, [data]);

  const handlePageChange = (newPage) => {
    setPage(newPage);
  };

  const handlePageSizeChange = (newPageSize) => {
    setPageSize(newPageSize);
  };

  const handleCreateApiKey = async () => {
    const response = await triggerGenerateAPIKey().unwrap();
    setNewApiToken(response?.account_api_token?.key ?? "");
    refetch();
  };

  return (
    <>
      <Heading heading={"API keys"} />
      <main className="flex flex-col gap-4 p-2 pt-4">
        <div className="flex items-center justify-between">
          <button
            className="text-sm bg-violet-600 hover:bg-violet-700 px-4 py-2 rounded-lg !text-white"
            onClick={handleCreateApiKey}>
            + API Key
          </button>
          {generateLoading && <CircularProgress color="primary" size={20} />}
        </div>
        <SuspenseLoader
          loading={isLoading}
          loader={<TableSkeleton noOfLines={7} />}>
          <Paper
            className="!shadow-none"
            sx={{ width: "100%", height: "360px" }}>
            {data?.account_api_tokens && (
              <DataGrid
                sx={{
                  ".MuiDataGrid-columnSeparator": {
                    display: "none",
                  },
                }}
                disableColumnMenu
                pagination
                paginationMode="server"
                rowCount={data?.meta?.total_count}
                pageSize={pageSize}
                onPageSizeChange={handlePageSizeChange}
                rowsPerPageOptions={[10, 20, 50]}
                onPageChange={handlePageChange}
                rows={data?.account_api_tokens}
                columns={
                  columns.map((column) => ({
                    ...column,
                    sortable: false,
                  })) as any
                }
                getRowId={(params) => params?.key}
                disableSelectionOnClick
              />
            )}

            {!data?.account_api_tokens && <NoAPIKeys />}
          </Paper>
        </SuspenseLoader>
      </main>
      <Snackbar
        open={Boolean(newApiToken)}
        anchorOrigin={{ vertical: "top", horizontal: "center" }}>
        <Alert severity="success" sx={{ width: "100%" }} onClose={() => setNewApiToken("")}
          action={
            <button
              className="font-medium underline"
              onClick={() => navigator.clipboard?.writeText(newApiToken)}>
              Copy once
            </button>
          }>
          Save this API token now; it will not be shown again: {newApiToken}
        </Alert>
      </Snackbar>
      <Snackbar
        open={isError}
        autoHideDuration={6000}
        anchorOrigin={{ vertical: "top", horizontal: "right" }}>
        <Alert severity="error" sx={{ width: "100%" }}>
          Something went wrong. Please contact Administrator
        </Alert>
      </Snackbar>
    </>
  );
};
export default ApiTokens;
